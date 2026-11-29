// Testbench de ejemplo para counter4 (no sintetizable).
`timescale 1ns/1ps

module tb;
    logic clk = 1'b0;
    logic rst_n = 1'b0;
    logic en = 1'b1;
    logic [3:0] q;

    counter4 dut (
        .clk(clk),
        .rst_n(rst_n),
        .en(en),
        .q(q)
    );

    always #5 clk = ~clk;

    initial begin
        repeat (2) @(posedge clk);
        rst_n <= 1'b1;
        repeat (4) @(posedge clk);
        #1;  // espera a que se apliquen las asignaciones no bloqueantes
        if (q !== 4'd4)
            $fatal(1, "FAIL: esperado 4, obtenido %0d", q);
        en <= 1'b0;
        repeat (3) @(posedge clk);
        #1;
        if (q !== 4'd4)
            $fatal(1, "FAIL: enable no frenó el contador, q=%0d", q);
        $display("PASS: counter4 reset/count/hold correctos");
        $finish;
    end
endmodule
