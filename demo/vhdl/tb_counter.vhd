-- Testbench del contador (no sintetizable): VHDL-2008, usa std.env.stop.
library ieee;
use ieee.std_logic_1164.all;
use ieee.numeric_std.all;
library std;
use std.env.all;

entity tb_counter is
end entity tb_counter;

architecture sim of tb_counter is
    constant CLK_PERIOD : time := 10 ns;
    signal clk          : std_logic := '0';
    signal rst_n        : std_logic := '0';
    signal en           : std_logic := '1';
    signal q            : std_logic_vector(3 downto 0);
begin
    clk <= not clk after CLK_PERIOD / 2;

    dut: entity work.counter
        generic map (WIDTH => 4)
        port map (
            clk   => clk,
            rst_n => rst_n,
            en    => en,
            q     => q
        );

    stimulus: process
    begin
        wait for 2 * CLK_PERIOD;
        rst_n <= '1';                       -- liberar reset

        wait for 4 * CLK_PERIOD;            -- 4 flancos con enable
        assert q = x"4"
            report "FAIL: esperado 4, obtenido " & integer'image(to_integer(unsigned(q)))
            severity failure;

        en <= '0';                          -- el contador debe frenar
        wait for 3 * CLK_PERIOD;
        assert q = x"4"
            report "FAIL: enable no frenó el contador, q=" & integer'image(to_integer(unsigned(q)))
            severity failure;

        report "PASS: counter reset/count/hold correctos" severity note;
        stop;
        wait;
    end process;
end architecture sim;
