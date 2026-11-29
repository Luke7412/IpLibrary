//------------------------------------------------------------------------------
// Project Name: IpLibrary
//------------------------------------------------------------------------------
// Author      : Lukas Vinkx (lvin)
// Description : 
//------------------------------------------------------------------------------
`include "svunit_defines.svh"
`timescale 1ns/1ps


module serializer_oserdese2_unit_test;
  import svunit_pkg::svunit_testcase;
  string name = "serializer_oserdese2_ut";
  svunit_testcase svunit_ut;


  //----------------------------------------------------------------------------
  localparam real SER_CLK_PERIOD = 10;
  localparam real PAR_CLK_PERIOD = 4*SER_CLK_PERIOD;

  logic       ser_clk;
  logic       par_clk;
  logic       par_rst_n;
  logic [7:0] par_data;
  logic       io_ser_clk;
  logic       io_ser_data;


  //----------------------------------------------------------------------------
  `SVUNIT_CLK_GEN(ser_clk, (SER_CLK_PERIOD/2))
  `SVUNIT_CLK_GEN(par_clk, (PAR_CLK_PERIOD/2))


  //----------------------------------------------------------------------------
  serializer_oserdese2 DUT (
    .*
  );


  //----------------------------------------------------------------------------
  function void build();
    svunit_ut = new(name);
  endfunction


  task setup();
    svunit_ut.setup();

    par_data <= '0;
    par_rst_n <= '0;

    wait_ticks(5);
    par_rst_n <= '1;
    wait_ticks(5);
  endtask


  task teardown();
    svunit_ut.teardown();

    #(5*PAR_CLK_PERIOD);
    par_rst_n <= '0;
  endtask


  //----------------------------------------------------------------------------
  task automatic wait_ticks(int ticks=1);
    repeat(ticks)
      @(posedge par_clk);
  endtask


  //----------------------------------------------------------------------------
  `SVUNIT_TESTS_BEGIN

  `SVTEST(test_)
    par_data <= 'h53;
    wait_ticks(100);

  `SVTEST_END



  //----------------------------------------------------------------------------
  `SVUNIT_TESTS_END

endmodule