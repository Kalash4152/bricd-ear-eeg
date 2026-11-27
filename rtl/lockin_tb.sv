`timescale 1ns/1ps

module lockin_tb #(
    parameter integer PROBE_HZ = 25,
    parameter integer WINDOW = 100,
    parameter bit FORCE_PRODUCT_BUFFER = 1'b0,
    localparam integer SUM_WIDTH = 36 + $clog2(WINDOW)
);
    reg clk = 1'b0;
    reg rst = 1'b0;
    reg sample_valid = 1'b0;
    reg signed [19:0] sample_in = '0;
    wire valid_out;
    wire signed [SUM_WIDTH-1:0] sum_i;
    wire signed [SUM_WIDTH-1:0] sum_q;

    lockin #(.PROBE_HZ(PROBE_HZ), .WINDOW(WINDOW), .FORCE_PRODUCT_BUFFER(FORCE_PRODUCT_BUFFER)) dut (
        .clk(clk), .rst(rst), .sample_valid(sample_valid), .sample_in(sample_in),
        .valid_out(valid_out), .sum_i(sum_i), .sum_q(sum_q)
    );

    integer stimuli;
    integer fields;
    integer cycle = 0;
    string stimulus_path;
    initial begin
        if (!$value$plusargs("stimulus=%s", stimulus_path))
            $fatal(1, "Supply +stimulus=PATH");
        stimuli = $fopen(stimulus_path, "r");
        if (!stimuli)
            $fatal(1, "Cannot open stimulus file");
        while (!$feof(stimuli)) begin
            fields = $fscanf(stimuli, "%d %d %d\n", rst, sample_valid, sample_in);
            if (fields != 3)
                $fatal(1, "Invalid input at cycle %0d", cycle);
            #5 clk = 1'b1;
            #1 $display("%0d,%0d,%0d,%0d", cycle, valid_out, sum_i, sum_q);
            #4 clk = 1'b0;
            cycle = cycle + 1;
        end
        $fclose(stimuli);
    end
endmodule
