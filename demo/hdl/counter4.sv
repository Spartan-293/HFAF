// Ejemplo sintetizable: contador de 4 bits con reset asíncrono y enable.
module counter4 (
    input  logic       clk,
    input  logic       rst_n,
    input  logic       en,
    output logic [3:0] q
);
    always_ff @(posedge clk or negedge rst_n) begin
        if (!rst_n)
            q <= 4'b0000;
        else if (en)
            q <= q + 4'd1;
    end
endmodule
