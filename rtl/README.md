# Sliding I/Q lock-in RTL

Run `python -m rtl.verify` from the repository root with Icarus Verilog and `vvp` on `PATH`. The pinned simulator is Icarus Verilog 12.0 (devel), `s20150603-1539-g2693dd32b`. Use `--iverilog` and `--vvp` with explicit executable paths when needed. `--output-dir` writes `stage8_rtl_verification.csv`, `stage8_rtl_resources.csv` and `stage8_rtl_reference_checks.csv` to a scratch location. `--vectors-dir` preserves each deterministic stimulus and its expected cycle outputs. Without this option the generated vectors and compiled simulators live in a temporary directory. No recorded samples enter these checks.

The project folder includes the ten stimulus and expected-output pairs in [results/local/rtl_vectors](../results/local/rtl_vectors/) and the [completed Vivado run log](../results/local/vivado-stage8.log). The CSV summaries remain in `results/`.

## Input and output contract

The input is a signed 20-bit sample. `sample_valid` accepts one sample at a rising clock edge, with no output backpressure. The reference phase and circular address advance only on an accepted sample. At the next rising edge, the saved products update the sums. `valid_out` asserts on that edge when a complete window exists. The first output is one clock after capturing the $N$th accepted sample. With no gaps, output throughput is one complete pair per clock. A stall can coincide with the delivery of the preceding sample's pending output.

Synchronous active-high `rst` takes priority over new input and any pending output. Reset clears the sums, phase, pointer, fill state and valid flags. It masks old memory contents until the first complete window after reset. Samples during stalls or reset do not enter the history. The sums can update while filling, so only use outputs marked by `valid_out`.

The references are positive cosine and positive sine. Round coefficients to nearest signed Q1.15 code, with ties to even and the positive rail clipped to 32767. The exact negative rail is −32768. The RTL retains integer correlation sums without further rounding or saturation. With a sample scaling of `L` volts per code and fixed window `N`, the peak voltage phasor in the nominal reference basis is `2 L (sum_i − j sum_q)/(N × 2^15)`. Complex front-end calibration and division by peak probe current belong downstream. Over 360 synthetic tone angles the reference coefficients alone introduce at most 0.57 ppm magnitude error at 25 Hz and 5.20 ppm at 90 Hz, with phase error below 0.00021°. Rail asymmetry gives coherent DC leakage because some reference-code period sums are −1. With 40–106 mV of DC, the raw reference basis yields 0.173–0.457 µV of coherent leakage at 25 Hz and 0.049–0.129 µV at 90 Hz. DC removal or compensation based on the measured input offset belongs at the system boundary. These coefficient-only predictions use a coherent window and exclude sample quantization, converter clipping and front-end calibration.

## Arithmetic and storage

At 25 Hz and 500 accepted samples/s, the reference repeats after 20 samples. One 20 × 16-bit sine table serves both branches, with cosine addressed five samples later modulo 20. At 90 Hz, the step is nine rotations per 50 samples and a quarter period does not fall on an integer reference address. Use a 50 × 32-bit table of cosine/sine pairs. These are 320 and 1,600 logical ROM bits, respectively. Reading sine and cosine in the same cycle requires two logical reads at 25 Hz and one paired read at 90 Hz. The implementation uses `case` lookup logic, so physical table mapping depends on the target.

When `N` is a multiple of the exact reference period, the departing and entering samples share the same quantized reference. The product-sum update is therefore `(x[n] − x[n−N]) × ref[n]`. Sign-extend the inputs before taking the 21-bit signed difference. Each difference times its 16-bit reference produces a full 37-bit signed term. In fallback mode, store both signed 36-bit products and subtract each departing product with sign extension. Misaligned windows automatically use the fallback, and `FORCE_PRODUCT_BUFFER` allows an equivalent coherent-window check. The fallback preserves the exact integer projection. Noncoherent projections can retain DC and the image term, so impedance recovery in that case still needs a nonorthogonal fit or equivalent correction.

Each final running sum is the sum of at most `N` signed 36-bit products. Provision `36 + ceil(log2 N)` bits per signed sum. The tested sums use 43, 44 and 45 bits for 100, 200 and 400 samples. The registered update adds sign-extended operands with one further guard bit before narrowing to the stored width. Simulation checks that the guard bit matches the retained sign. With an incoherent window of 99 samples the sums use 43 bits. Both modes elaborate two parallel multiplication operators and take one clock from input capture to the corresponding sum output.

| Window samples | Raw sample history | Two product histories | Buffer-only reduction |
|---:|---:|---:|---:|
| 100 | 2,000 bits | 7,200 bits | 3.6× |
| 200 | 4,000 bits | 14,400 bits | 3.6× |
| 400 | 8,000 bits | 28,800 bits | 3.6× |

The 99-sample fallback uses 7,128 history bits. The table compares history storage and excludes reference, accumulator, pipeline and control state. The simulator confirms multiplication operators after elaboration. At a uniform 500 Hz sample cadence the 100-sample average describes a midpoint 99 ms before its newest sample. The one-clock RTL pipeline latency is separate from this averaging delay.

## Verification coverage

The independent Python direct reference recomputes the last `N` integer products from the accepted sample sequence. A second Python model implements circular-buffer recurrence. The full-cycle Icarus trace is compared against both and must agree in valid flags, output pairs and reset behavior. Test both frequency tables with 100, 200, 400 and 99 samples, and force product history at 100 samples to check coherent equivalence. The corpus includes zero, both rails, alternating rails, maximum signed differences, high-correlation stress in both directions of both channels, six tone phases, seeded full-range samples, repeated wraparound, changed inactive inputs during stalls, pending-output reset and reuse with uncleared buffer memory. The ten configurations produced 46,676 valid pairs in 86,912 checked clocks with zero mismatches. The resource verifier also reads the elaboration to check the memory arrays and multiplier widths.

## Illustrative FPGA mapping

Vivado 2024.1 synthesized the four 100-sample variants for Artix-7 `xc7a35tcpg236-1`. To reproduce the mapped primitive counts, use a scratch working directory and pass absolute paths to `rtl/synthesize.tcl` and the output CSV:

```powershell
$bricProject = (Get-Location).Path
$bricBuild = Join-Path ([System.IO.Path]::GetTempPath()) ("bricd-vivado-" + [guid]::NewGuid().ToString("N"))
New-Item -ItemType Directory -Path $bricBuild | Out-Null
Push-Location -LiteralPath $bricBuild
try {
    vivado -mode batch -nojournal -nolog -source "$bricProject/rtl/synthesize.tcl" `
        -tclargs "$bricProject/results/stage8_rtl_fpga_mapping.csv"
} finally {
    Pop-Location
}
```

| Probe | Buffer | DSP48E1 cells | Logic LUT primitives | Flip-flop primitives |
|---:|---|---:|---:|---:|
| 25 Hz | Raw | 2 | 97 | 22 |
| 25 Hz | Product | 6 | 205 | 28 |
| 90 Hz | Raw | 2 | 103 | 23 |
| 90 Hz | Product | 6 | 211 | 29 |

At both frequencies, the raw variant uses two DSP48E1 cells with `USE_MULT=MULTIPLY`. The product variant uses four cells with `USE_MULT=MULTIPLY` and two with `USE_MULT=NONE`. These mapped counts describe Vivado's arithmetic implementation. Each variant still has two multiplication operators in the elaborated RTL. Vivado infers distributed RAM for both histories. The full histogram in `results/stage8_rtl_fpga_mapping.csv` includes memory wrappers and their internal cells, so sums across those levels would count some resources twice. These are unplaced synthesis results for one tool and FPGA part. Clock rate, routed timing, silicon area and power remain unmeasured.
