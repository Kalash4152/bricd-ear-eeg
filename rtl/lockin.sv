`timescale 1ns/1ps

// Sliding positive-cosine and positive-sine correlation sums.
module lockin #(
    parameter integer PROBE_HZ = 25,
    parameter integer WINDOW = 100,
    parameter bit FORCE_PRODUCT_BUFFER = 1'b0,
    localparam integer SUM_WIDTH = 36 + $clog2(WINDOW)
) (
    input  wire clk,
    input  wire rst,
    input  wire sample_valid,
    input  wire signed [19:0] sample_in,
    output reg  valid_out,
    output reg  signed [SUM_WIDTH-1:0] sum_i,
    output reg  signed [SUM_WIDTH-1:0] sum_q
);
    localparam integer PERIOD = PROBE_HZ == 25 ? 20 : 50;
    localparam integer PHASE_WIDTH = $clog2(PERIOD);
    localparam integer ADDRESS_WIDTH = $clog2(WINDOW > 1 ? WINDOW : 2);
    localparam integer FILL_WIDTH = $clog2(WINDOW + 1);
    localparam bit USE_RAW_BUFFER = WINDOW % PERIOD == 0 && !FORCE_PRODUCT_BUFFER;

    localparam [PHASE_WIDTH-1:0] LAST_PHASE = PHASE_WIDTH'(PERIOD - 1);
    localparam [ADDRESS_WIDTH-1:0] LAST_ADDRESS = ADDRESS_WIDTH'(WINDOW - 1);
    localparam [FILL_WIDTH-1:0] FULL_COUNT = FILL_WIDTH'(WINDOW);
    localparam [FILL_WIDTH-1:0] BEFORE_FULL = FILL_WIDTH'(WINDOW - 1);

    reg [PHASE_WIDTH-1:0] phase;
    reg [ADDRESS_WIDTH-1:0] address;
    reg [FILL_WIDTH-1:0] fill;
    wire full = fill == FULL_COUNT;
    wire signed [15:0] cosine;
    wire signed [15:0] sine;
    wire signed [36:0] delta_i;
    wire signed [36:0] delta_q;

    function automatic signed [15:0] sine_25(input logic [4:0] index);
        case (index)
            0: sine_25 = 16'sd0;
            1: sine_25 = 16'sd10126;
            2: sine_25 = 16'sd19261;
            3: sine_25 = 16'sd26510;
            4: sine_25 = 16'sd31164;
            5: sine_25 = 16'sd32767;
            6: sine_25 = 16'sd31164;
            7: sine_25 = 16'sd26510;
            8: sine_25 = 16'sd19261;
            9: sine_25 = 16'sd10126;
            10: sine_25 = 16'sd0;
            11: sine_25 = -16'sd10126;
            12: sine_25 = -16'sd19261;
            13: sine_25 = -16'sd26510;
            14: sine_25 = -16'sd31164;
            15: sine_25 = 16'sh8000;
            16: sine_25 = -16'sd31164;
            17: sine_25 = -16'sd26510;
            18: sine_25 = -16'sd19261;
            19: sine_25 = -16'sd10126;
            default: sine_25 = 16'sd0;
        endcase
    endfunction

    function automatic [31:0] pair_90(input logic [5:0] index);
        case (index)
            0: pair_90 = {16'sd32767, 16'sd0};
            1: pair_90 = {16'sd13952, 16'sd29649};
            2: pair_90 = {-16'sd20887, 16'sd25248};
            3: pair_90 = {-16'sd31739, -16'sd8149};
            4: pair_90 = {-16'sd6140, -16'sd32188};
            5: pair_90 = {16'sd26510, -16'sd19261};
            6: pair_90 = {16'sd28715, 16'sd15786};
            7: pair_90 = {-16'sd2058, 16'sd32703};
            8: pair_90 = {-16'sd30467, 16'sd12063};
            9: pair_90 = {-16'sd23887, -16'sd22431};
            10: pair_90 = {16'sd10126, -16'sd31164};
            11: pair_90 = {16'sd32510, -16'sd4107};
            12: pair_90 = {16'sd17558, 16'sd27667};
            13: pair_90 = {-16'sd17558, 16'sd27667};
            14: pair_90 = {-16'sd32510, -16'sd4107};
            15: pair_90 = {-16'sd10126, -16'sd31164};
            16: pair_90 = {16'sd23887, -16'sd22431};
            17: pair_90 = {16'sd30467, 16'sd12063};
            18: pair_90 = {16'sd2058, 16'sd32703};
            19: pair_90 = {-16'sd28715, 16'sd15786};
            20: pair_90 = {-16'sd26510, -16'sd19261};
            21: pair_90 = {16'sd6140, -16'sd32188};
            22: pair_90 = {16'sd31739, -16'sd8149};
            23: pair_90 = {16'sd20887, 16'sd25248};
            24: pair_90 = {-16'sd13952, 16'sd29649};
            25: pair_90 = {16'sh8000, 16'sd0};
            26: pair_90 = {-16'sd13952, -16'sd29649};
            27: pair_90 = {16'sd20887, -16'sd25248};
            28: pair_90 = {16'sd31739, 16'sd8149};
            29: pair_90 = {16'sd6140, 16'sd32188};
            30: pair_90 = {-16'sd26510, 16'sd19261};
            31: pair_90 = {-16'sd28715, -16'sd15786};
            32: pair_90 = {16'sd2058, -16'sd32703};
            33: pair_90 = {16'sd30467, -16'sd12063};
            34: pair_90 = {16'sd23887, 16'sd22431};
            35: pair_90 = {-16'sd10126, 16'sd31164};
            36: pair_90 = {-16'sd32510, 16'sd4107};
            37: pair_90 = {-16'sd17558, -16'sd27667};
            38: pair_90 = {16'sd17558, -16'sd27667};
            39: pair_90 = {16'sd32510, 16'sd4107};
            40: pair_90 = {16'sd10126, 16'sd31164};
            41: pair_90 = {-16'sd23887, 16'sd22431};
            42: pair_90 = {-16'sd30467, -16'sd12063};
            43: pair_90 = {-16'sd2058, -16'sd32703};
            44: pair_90 = {16'sd28715, -16'sd15786};
            45: pair_90 = {16'sd26510, 16'sd19261};
            46: pair_90 = {-16'sd6140, 16'sd32188};
            47: pair_90 = {-16'sd31739, 16'sd8149};
            48: pair_90 = {-16'sd20887, -16'sd25248};
            49: pair_90 = {16'sd13952, -16'sd29649};
            default: pair_90 = 32'd0;
        endcase
    endfunction

    generate
        if (PROBE_HZ == 25) begin : gen_reference_25
            // Five additional accepted samples add +90 degrees at 25 Hz.
            wire [4:0] cosine_index = phase < 15 ? phase + 5'd5 : phase - 5'd15;
            assign sine = sine_25(phase);
            assign cosine = sine_25(cosine_index);
        end else if (PROBE_HZ == 90) begin : gen_reference_90
            // At 90 Hz a quarter-cycle is not an integer phase address.
            assign {cosine, sine} = pair_90(phase);
        end else begin : gen_bad_probe
            initial $fatal(1, "Supported probe frequencies are 25 and 90 Hz at 500 samples/s");
        end
    endgenerate

    generate
        if (USE_RAW_BUFFER) begin : gen_raw_buffer
            reg signed [19:0] history [0:WINDOW-1];
            wire signed [19:0] old_sample = full ? history[address] : 20'sd0;
            wire signed [20:0] difference =
                $signed({sample_in[19], sample_in}) - $signed({old_sample[19], old_sample});
            assign delta_i = difference * cosine;
            assign delta_q = difference * sine;

            always @(posedge clk)
                if (!rst && sample_valid)
                    history[address] <= sample_in;
        end else begin : gen_product_buffer
            reg signed [35:0] history_i [0:WINDOW-1];
            reg signed [35:0] history_q [0:WINDOW-1];
            wire signed [35:0] old_i = full ? history_i[address] : 36'sd0;
            wire signed [35:0] old_q = full ? history_q[address] : 36'sd0;
            wire signed [35:0] product_i = sample_in * cosine;
            wire signed [35:0] product_q = sample_in * sine;
            assign delta_i = $signed({product_i[35], product_i}) - $signed({old_i[35], old_i});
            assign delta_q = $signed({product_q[35], product_q}) - $signed({old_q[35], old_q});

            always @(posedge clk) begin
                if (!rst && sample_valid) begin
                    history_i[address] <= product_i;
                    history_q[address] <= product_q;
                end
            end
        end
    endgenerate

    reg pending_valid;
    reg pending_full;
    reg signed [36:0] pending_i;
    reg signed [36:0] pending_q;
    wire signed [SUM_WIDTH:0] accumulator_i = $signed({sum_i[SUM_WIDTH-1], sum_i});
    wire signed [SUM_WIDTH:0] accumulator_q = $signed({sum_q[SUM_WIDTH-1], sum_q});
    wire signed [SUM_WIDTH:0] pending_i_extended = {{(SUM_WIDTH-36){pending_i[36]}}, pending_i};
    wire signed [SUM_WIDTH:0] pending_q_extended = {{(SUM_WIDTH-36){pending_q[36]}}, pending_q};
    wire signed [SUM_WIDTH:0] next_i = accumulator_i + pending_i_extended;
    wire signed [SUM_WIDTH:0] next_q = accumulator_q + pending_q_extended;

    always @(posedge clk) begin
        if (rst) begin
            phase <= '0;
            address <= '0;
            fill <= '0;
            pending_valid <= 1'b0;
            pending_full <= 1'b0;
            pending_i <= '0;
            pending_q <= '0;
            valid_out <= 1'b0;
            sum_i <= '0;
            sum_q <= '0;
        end else begin
            valid_out <= pending_valid && pending_full;
            if (pending_valid) begin
                sum_i <= next_i[SUM_WIDTH-1:0];
                sum_q <= next_q[SUM_WIDTH-1:0];
            end

            pending_valid <= sample_valid;
            if (sample_valid) begin
                phase <= phase == LAST_PHASE ? '0 : phase + 1'b1;
                address <= address == LAST_ADDRESS ? '0 : address + 1'b1;
                if (!full)
                    fill <= fill + 1'b1;
                pending_full <= full || fill == BEFORE_FULL;
                pending_i <= delta_i;
                pending_q <= delta_q;
            end
        end
    end

    // The guard bit must agree with the retained sign before narrowing.
    `ifndef SYNTHESIS
    always @(posedge clk)
        if (!rst && pending_valid &&
            (next_i[SUM_WIDTH] != next_i[SUM_WIDTH-1] ||
             next_q[SUM_WIDTH] != next_q[SUM_WIDTH-1]))
            $fatal(1, "Lock-in accumulator overflow");
    `endif
endmodule
