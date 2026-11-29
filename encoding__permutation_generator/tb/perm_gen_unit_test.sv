
`include "svunit_defines.svh"
`timescale 1ns/1ps


module perm_gen_unit_test;
  import svunit_pkg::svunit_testcase;
  string name = "perm_gen_ut";
  svunit_testcase svunit_ut;


  //----------------------------------------------------------------------------
  localparam int CLK_PERIOD = 10; 
  
  logic clk;
  logic rst_n;
  logic init;
  logic next;
  logic [7:0] index;

  //----------------------------------------------------------------------------
  `SVUNIT_CLK_GEN(clk, (CLK_PERIOD/2))


  //----------------------------------------------------------------------------
  perm_gen DUT (.*);


  //----------------------------------------------------------------------------
  function void build();
    svunit_ut = new(name);
  endfunction


  task setup();
    svunit_ut.setup();

    rst_n <= '0;
    init <= '0;
    next <= '0;

    wait_ticks(5);
    rst_n <= '1;
    wait_ticks(5);
  endtask


  task teardown();
    svunit_ut.teardown();
    
    #(5*CLK_PERIOD);
    rst_n <= '1;
  endtask


  //----------------------------------------------------------------------------
  task automatic wait_ticks(int ticks=1);
    repeat(ticks)
      @(posedge clk);
  endtask

  task run_init();
    init <= '1;
    wait_ticks();
    init <= '0;
  endtask

  task run_next();
    next <= '1;
    wait_ticks();
    next <= '0;
  endtask

  //----------------------------------------------------------------------------
  `SVUNIT_TESTS_BEGIN


  `SVTEST(test_)
    wait_ticks(15);
    run_init();

    repeat(10) begin
      wait_ticks(15);
      run_next();
    end

    wait_ticks(15);
  `SVTEST_END


  //----------------------------------------------------------------------------
  `SVUNIT_TESTS_END

endmodule
