
`include "svunit_defines.svh"
`timescale 1ns/1ps


module axi4s_framing_unit_test;
  import svunit_pkg::svunit_testcase;
  string name = "axi4s_framing_ut";
  svunit_testcase svunit_ut;


  //----------------------------------------------------------------------------
  import axi4s_pkg::*;

  localparam real ACLK_PERIOD = 10ns;

  localparam bit [7:0] ESCAPE_BYTE = 8'h7F;
  localparam bit [7:0] START_BYTE  = 8'h7D;
  localparam bit [7:0] STOP_BYTE   = 8'h7E;

  localparam int TDATA_WIDTH = 8;

  logic aclk;
  logic aresetn;

  typedef Axi4s_Transaction #(.TDATA_WIDTH (TDATA_WIDTH)) Transaction;
  Axi4s_Master #(.TDATA_WIDTH (TDATA_WIDTH)) frame_master;
  Axi4s_Slave #(.TDATA_WIDTH (TDATA_WIDTH)) frame_slave;

  Axi4s_Intf #(.TDATA_WIDTH (TDATA_WIDTH)) rx_byte_intf (aclk, aresetn);
  Axi4s_Intf #(.TDATA_WIDTH (TDATA_WIDTH)) rx_frame_intf (aclk, aresetn);
  Axi4s_Intf #(.TDATA_WIDTH (TDATA_WIDTH)) tx_byte_intf (aclk, aresetn);
  Axi4s_Intf #(.TDATA_WIDTH (TDATA_WIDTH)) tx_frame_intf (aclk, aresetn);


  //----------------------------------------------------------------------------
  `SVUNIT_CLK_GEN(aclk, (ACLK_PERIOD/2))


  //----------------------------------------------------------------------------
   framing #(
    .ESCAPE_BYTE (ESCAPE_BYTE),
    .START_BYTE  (START_BYTE),
    .STOP_BYTE   (STOP_BYTE)
  ) DUT (
    .aclk             (aclk),
    .aresetn          (aresetn),
    .rx_byte_tvalid   (rx_byte_intf.tvalid),
    .rx_byte_tready   (rx_byte_intf.tready),
    .rx_byte_tdata    (rx_byte_intf.tdata),
    .rx_frame_tvalid  (rx_frame_intf.tvalid),
    .rx_frame_tready  (rx_frame_intf.tready),
    .rx_frame_tdata   (rx_frame_intf.tdata),
    .rx_frame_tlast   (rx_frame_intf.tlast),
    .tx_byte_tvalid   (tx_byte_intf.tvalid),
    .tx_byte_tready   (tx_byte_intf.tready),
    .tx_byte_tdata    (tx_byte_intf.tdata),
    .tx_frame_tvalid  (tx_frame_intf.tvalid),
    .tx_frame_tready  (tx_frame_intf.tready),
    .tx_frame_tdata   (tx_frame_intf.tdata),
    .tx_frame_tlast   (tx_frame_intf.tlast)
  );

  // Loopback
  assign rx_byte_intf.tvalid = tx_byte_intf.tvalid;
  assign tx_byte_intf.tready = rx_byte_intf.tready;
  assign rx_byte_intf.tdata = tx_byte_intf.tdata;



  //----------------------------------------------------------------------------
  function void build();
    svunit_ut = new(name);
    frame_master = new(tx_frame_intf);
    frame_slave = new(rx_frame_intf);
  endfunction


  task setup();
    svunit_ut.setup();
    frame_master.start();
    frame_slave.start();

    aresetn <= '0;
    wait_ticks(5);
    aresetn <= '1;
    wait_ticks(5);
  endtask


  task teardown();
    svunit_ut.teardown();
    frame_master.stop();
    frame_slave.stop();

    #(5*ACLK_PERIOD);
    aresetn <= '0;
  endtask


  //----------------------------------------------------------------------------
  task automatic wait_ticks(int ticks=1);
    repeat(ticks)
      @(posedge rx_byte_intf.aclk);
  endtask

  task automatic send_beat(logic [7:0] tdata, tlast);
    frame_master.send_beat(.tdata(tdata), .tlast(tlast));
  endtask


  //----------------------------------------------------------------------------
  `SVUNIT_TESTS_BEGIN


  `SVTEST(test_)
    frame_slave.configure(.mode(s_ON));

    wait_ticks(10);
    send_beat('h00, '0);
    send_beat('h01, '0);
    send_beat('h02, '0);
    send_beat('h03, '1);

    wait_ticks(10);
    send_beat('h03, '1);

    wait_ticks(10);
    send_beat('h00, '0);
    send_beat(STOP_BYTE, '0);
    send_beat('h02, '0);
    send_beat('h03, '1);   

    wait_ticks(10);
    send_beat('h00, '0);
    send_beat('h01, '0);
    send_beat('h02, '0);
    send_beat(STOP_BYTE, '1); 

    wait_ticks(10);
    send_beat(STOP_BYTE, '0);
    send_beat('h01, '0);
    send_beat('h02, '0);
    send_beat('h03, '1); 

    wait_ticks(10);
    send_beat(STOP_BYTE, '1);

    wait_ticks(10);
    send_beat(STOP_BYTE, '1);
  `SVTEST_END

 
  //----------------------------------------------------------------------------
  `SVUNIT_TESTS_END

endmodule
