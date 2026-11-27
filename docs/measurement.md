# Measurement model and predictions

## Two-contact path

```mermaid
flowchart LR
    I[Known sinusoidal current] --> E[Series resistance plus parallel R and C at ear]
    E --> T[Tissue and return contact]
    T --> I
```

The voltage spans the ear contact and tissue-plus-return in series. The model assumes the sensing input does not load the path and the source delivers the commanded current. With `ω = 2πf`,

```text
Z_ear(f)  = R_series + 1 / (1/R_parallel + jωC)
Z_path(f) = Z_ear(f) + Z_return(f)
V_peak(f) = I_peak × Z_path(f)
Ẑ_ear(f)  = V̂_peak(f) / I_peak − Z_return(f)
```

If the front end has response `H(f)`, divide `V̂_peak` by `H(f)` before subtracting the return. Subtract the return in complex units. A magnitude-only subtraction gives a different answer when the ear reactance is nonzero. A return change `ΔZ_return` appears as `ΔZ_return` in the inferred ear if the estimator holds the return fixed. Stage 6.4 will test a changed return.

The synthetic baseline uses 50 kΩ in series with 400 kΩ in parallel with 10 nF, a fixed resistive 20 kΩ tissue-plus-return term, and 1 nA peak at 25 Hz. It predicts 381.957275 kΩ at −28.148387° for the ear and 399.703226 kΩ at −26.795775° for the path, corresponding to a path voltage of 399.703226 µV peak. The 500 samples/s baseline uses 100 samples, or five probe cycles per window.

## I/Q, factor of two and sign

For `v[n] = A cos(θ[n] + φ)`, the cosine product is `A/2 × [cos φ + cos(2θ + φ)]`. The positive-sine product is `A/2 × [sin(2θ + φ) − sin φ]`. On a coherent window below Nyquist, the double-frequency terms sum to zero, leaving `I = A cos φ / 2` and `Q = −A sin φ / 2`. The peak phasor is `2(I − jQ)`. It uses a positive-frequency cosine convention, so a capacitive phase is negative. The independent reference fits the cosine, sine and DC offset coefficients jointly before using the first two as `a − jb`.

## White-noise bound

Let `v[n] = x cos θ[n] − y sin θ[n] + d + ε[n]`, with frequency known and independent `ε[n] ~ N(0, σ²)`. For `N` coherent samples, the three columns are orthogonal and have squared norms `N/2`, `N/2` and `N`. The Fisher information for `(x, y, d)` is `diag(N/2, N/2, N)/σ²`. The linear least-squares phasor attains coordinate variances `s² = 2σ²/N`, uncorrelated with each other and with the fitted DC. Its RMS complex voltage error is `√2s = 2σ/√N`. For the idealized `N = 100` and `σ = 20 µV` white-sample case, `s = 2.828427 µV` and complex RMS error is `4.000000 µV`. The modeled front end colors the amplifier noise. Its 25 Hz prediction is **6.230020 µV** at about the same sample RMS, using the input-referred density and filtered PSD. [Stage 4 preflight](stage4_preflight.md)

For `A = √(x²+y²) > 0`, the gradients of magnitude and phase are a radial unit vector and an orthogonal tangential unit vector scaled by `1/A`. Propagating the coordinate covariance gives high-SNR variances `s²` and `s²/A²` in radians squared, respectively. These are local bounds for the coordinate transformation. The nonlinear magnitude and phase are not generally unbiased at low SNR, and phase is undefined when the true amplitude is zero.

## Low-SNR magnitude predictions

Isotropic Gaussian coordinate noise makes the measured magnitude Rician, or Rayleigh when `A = 0`. Summing the two coordinate second moments gives `E[|V̂|²] = A² + 2s²`. With normalized true amplitude `ρ = A/s`, the squared normalized measured magnitude is a mixture of chi-square distributions with `2 + 2k` degrees of freedom and `k ~ Poisson(ρ²/2)`. For each `k`, its square-root mean is `√2 Γ(k+3/2)/Γ(k+1)`. Averaging those means gives the predicted bias without fitting simulation output.

Before running the simulation, the expected relative increases at `ρ = 2, 3, 5` are 13.62%, 5.75% and 2.02%. The zero-amplitude mean is `s√(π/2)`, or **3.544908 µV** at the baseline white-noise level. Its RMS is `s√2 = 4.000000 µV`. The relative bias is undefined at zero true amplitude.
