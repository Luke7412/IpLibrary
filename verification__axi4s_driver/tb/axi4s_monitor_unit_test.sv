//------------------------------------------------------------------------------
// Project Name: IpLibrary
//------------------------------------------------------------------------------
// Author      : Lukas Vinkx (lvin)
// Description : 
//------------------------------------------------------------------------------
`include "svunit_defines.svh"
`timescale 1ns/1ps


module axi4s_monitor_unit_test;
  import svunit_pkg::svunit_testcase;

  string name = "axi4s_monitor_ut";
  svunit_testcase svunit_ut;


  //----------------------------------------------------------------------------
  import axi4s_pkg::*;

  localparam real ACLK_PERIOD = 10ns;

  localparam int TDATA_WIDTH = 8;
  localparam int TKEEP_WIDTH = TDATA_WIDTH/8;
  localparam int TSTRB_WIDTH = TDATA_WIDTH/8;
  localparam int TUSER_WIDTH = 1;
  localparam int TDEST_WIDTH = 1;
  localparam int TID_WIDTH   = 1;

  logic aclk;
  logic aresetn;

  typedef Axi4s_Transaction #(
    TDATA_WIDTH, TKEEP_WIDTH, TSTRB_WIDTH, TUSER_WIDTH, TDEST_WIDTH, TID_WIDTH
  ) Transaction;

  Axi4s_Monitor #(
    TDATA_WIDTH, TKEEP_WIDTH, TSTRB_WIDTH, TUSER_WIDTH, TDEST_WIDTH, TID_WIDTH
  ) monitor;

  Axi4s_Intf #(
    TDATA_WIDTH, TKEEP_WIDTH, TSTRB_WIDTH, TUSER_WIDTH, TDEST_WIDTH, TID_WIDTH
  ) intf (aclk, aresetn);


  //----------------------------------------------------------------------------
  `SVUNIT_CLK_GEN(aclk, (ACLK_PERIOD/2))


  //----------------------------------------------------------------------------
  


  //----------------------------------------------------------------------------
  function void build();
    svunit_ut = new(name);
    monitor = new(intf);
  endfunction


  task setup();
    svunit_ut.setup();
    monitor.start();

    aresetn <= '0;
    intf.tvalid <= '0;
    intf.tready <= '0;

    wait_ticks(5);
    aresetn <= '1;
    wait_ticks(5);
  endtask


  task teardown();
    svunit_ut.teardown();
    monitor.stop();

    #(5*ACLK_PERIOD);
  endtask


  //----------------------------------------------------------------------------
  task automatic wait_ticks(int ticks=1);
    repeat(ticks)
      @(posedge aclk);
  endtask

  task transact(
    logic [TDATA_WIDTH-1:0] tdata,
    logic [TKEEP_WIDTH-1:0] tkeep,
    logic [TSTRB_WIDTH-1:0] tstrb,
    logic [TUSER_WIDTH-1:0] tuser,
    logic [TDEST_WIDTH-1:0] tdest,
    logic [TID_WIDTH-1:0]   tid,
    logic                   tlast,
    int delay = 0
  );
    intf.tvalid <= '1;
    intf.tdata  <= tdata;
    intf.tkeep  <= tkeep;
    intf.tstrb  <= tstrb;
    intf.tuser  <= tuser;
    intf.tdest  <= tdest;
    intf.tid    <= tid;
    intf.tlast  <= tlast;
    wait_ticks(delay);
    intf.tready <= '1;
    wait_ticks(1);
    intf.tvalid <= '0;
    intf.tready <= '0;
  endtask


  //----------------------------------------------------------------------------
  `SVUNIT_TESTS_BEGIN


  `SVTEST(test_single_transaction)
    transact(
      .tdata(0), .tkeep(0), .tstrb(0), .tuser(0), .tdest(0), .tid(0), .tlast(0), 
      .delay(0)
    );

    wait_ticks();
    `FAIL_IF(monitor.queue.size() != 1);
  `SVTEST_END

  `SVTEST(test_transaction_in_reset)
    aresetn <= '0;
    wait_ticks();

    transact(
      .tdata(0), .tkeep(0), .tstrb(0), .tuser(0), .tdest(0), .tid(0), .tlast(0), 
      .delay(0)
    );

    wait_ticks();
    `FAIL_IF(monitor.queue.size() != 0);
  `SVTEST_END

  //----------------------------------------------------------------------------
  `SVUNIT_TESTS_END

endmodule
