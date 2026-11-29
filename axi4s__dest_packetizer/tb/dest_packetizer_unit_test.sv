
`include "svunit_defines.svh"
`timescale 1ns/1ps


module dest_packetizer_unit_test;
  import svunit_pkg::svunit_testcase;
  string name = "dest_packetizer_ut";
  svunit_testcase svunit_ut;


  //----------------------------------------------------------------------------
  localparam real ACLK_PERIOD = 10ns;

  logic       aclk;
  logic       aresetn;
  logic       rx_frame_tvalid;
  logic       rx_frame_tready;
  logic       rx_frame_tlast;
  logic [7:0] rx_frame_tdata;
  logic       tx_frame_tvalid;
  logic       tx_frame_tready;
  logic       tx_frame_tlast;
  logic [7:0] tx_frame_tdata;
  logic       rx_packet_tvalid;
  logic       rx_packet_tready;
  logic       rx_packet_tlast;
  logic [7:0] rx_packet_tdata;
  logic [2:0] rx_packet_tid;
  logic       tx_packet_tvalid;
  logic       tx_packet_tready;
  logic       tx_packet_tlast;
  logic [7:0] tx_packet_tdata;
  logic [2:0] tx_packet_tid;


  //----------------------------------------------------------------------------
  `SVUNIT_CLK_GEN(aclk, (ACLK_PERIOD/2))


  //----------------------------------------------------------------------------
  dest_packetizer DUT (.*);


  //----------------------------------------------------------------------------
  function void build();
    svunit_ut = new(name);
  endfunction


  task setup();
    svunit_ut.setup();
  endtask


  task teardown();
    svunit_ut.teardown();
  endtask


  //----------------------------------------------------------------------------


  //----------------------------------------------------------------------------
  `SVUNIT_TESTS_BEGIN


  `SVTEST(test_)
    
  `SVTEST_END

 
  //----------------------------------------------------------------------------
  `SVUNIT_TESTS_END

endmodule
