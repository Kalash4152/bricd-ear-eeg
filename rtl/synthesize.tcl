# Illustrative mapped resource counts. Run Vivado in batch mode from the workspace.
if {$argc != 1} {
    error "Provide the output CSV path as the first Tcl argument"
}
set output_path [file normalize [lindex $argv 0]]
set source [file join [file dirname [file normalize [info script]]] lockin.sv]
set part xc7a35tcpg236-1
set rows {}

proc cell_count {counts names} {
    set total 0
    foreach name $names {
        if {[dict exists $counts $name]} {
            incr total [dict get $counts $name]
        }
    }
    return $total
}

read_verilog -sv $source
foreach probe {25 90} {
    foreach buffer {raw product} {
        set force_product [expr {$buffer eq "product"}]
        synth_design -top lockin -part $part -flatten_hierarchy rebuilt \
            -generic "PROBE_HZ=$probe WINDOW=100 FORCE_PRODUCT_BUFFER=$force_product"

        set counts [dict create]
        foreach cell [get_cells -hierarchical -filter {IS_PRIMITIVE}] {
            dict incr counts [get_property REF_NAME $cell]
        }
        set dsp_modes [dict create]
        foreach cell [get_cells -hierarchical -filter {REF_NAME == DSP48E1}] {
            set mode [get_property -quiet USE_MULT $cell]
            if {$mode eq ""} {
                set mode unspecified
            }
            dict incr dsp_modes $mode
        }
        set modes {}
        foreach mode [lsort [dict keys $dsp_modes]] {
            lappend modes "$mode=[dict get $dsp_modes $mode]"
        }
        set types {}
        foreach name [lsort [dict keys $counts]] {
            lappend types "$name=[dict get $counts $name]"
        }
        set fields [list vivado_mapped_synthesis_only "[version -short]" $part $probe 100 $buffer \
            [cell_count $counts {DSP48E1}] [cell_count $counts {LUT1 LUT2 LUT3 LUT4 LUT5 LUT6 LUT6_2}] \
            [cell_count $counts {FDRE FDSE FDCE FDPE}] [join $modes {;}] [join $types {;}]]
        lappend rows [join $fields ,]
        close_design
    }
}

file mkdir [file dirname $output_path]
set stream [open $output_path w]
puts $stream "evidence,vivado_version,part,probe_hz,window_samples,buffer,dsp48e1_cells,lut_logic_primitives,flip_flop_primitives,dsp_use_mult_counts,all_primitive_counts"
foreach row $rows {
    puts $stream $row
}
close $stream
