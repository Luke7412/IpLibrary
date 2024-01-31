

//------------------------------------------------------------------------------
module serializer_oserdese2 (
  input  logic       ser_clk,
  input  logic       par_clk,
  input  logic       par_rst_n,
  input  logic [7:0] par_data,
  
  output logic       io_ser_clk,
  output logic       io_ser_data
);
  

  //----------------------------------------------------------------------------
  OSERDESE2 #(
    .DATA_RATE_OQ   ("DDR"),    // DDR, SDR
    .DATA_RATE_TQ   ("DDR"),    // DDR, BUF, SDR
    .DATA_WIDTH     (8),        // Parallel data width (2-8,10,14)
    .INIT_OQ        (1'b0),     // Initial value of OQ output (1'b0,1'b1)
    .INIT_TQ        (1'b0),     // Initial value of TQ output (1'b0,1'b1)
    .SERDES_MODE    ("MASTER"), // MASTER, SLAVE
    .SRVAL_OQ       (1'b0),     // OQ output value when SR is used (1'b0,1'b1)
    .SRVAL_TQ       (1'b0),     // TQ output value when SR is used (1'b0,1'b1)
    .TBYTE_CTL      ("FALSE"),  // Enable tristate byte operation (FALSE, TRUE)
    .TBYTE_SRC      ("FALSE"),  // Tristate byte source (FALSE, TRUE)
    .TRISTATE_WIDTH (1)         // 3-state converter width (1,4)
  ) i_OSERDESE2_data (
    .OFB        (),             // 1-bit output: Feedback path for data
    .OQ         (io_ser_data),  // 1-bit output: Data path output
    .SHIFTOUT1  (),             // SHIFTOUT1 / SHIFTOUT2: 1-bit (each) output: Data output expansion (1-bit each)
    .SHIFTOUT2  (),
    .TBYTEOUT   (),             // 1-bit output: Byte group tristate
    .TFB        (),             // 1-bit output: 3-state control
    .TQ         (),             // 1-bit output: 3-state control
    .CLK        (ser_clk),      // 1-bit input: High speed clock
    .CLKDIV     (par_clk),      // 1-bit input: Divided clock
    .D1         (par_data[0]),  // D1 - D8: 1-bit (each) input: Parallel data inputs (1-bit each)
    .D2         (par_data[1]),
    .D3         (par_data[2]),
    .D4         (par_data[3]),
    .D5         (par_data[4]),
    .D6         (par_data[5]),
    .D7         (par_data[6]),
    .D8         (par_data[7]),
    .OCE        ('1),           // 1-bit input: Output data clock enable
    .RST        (!par_rst_n),   // 1-bit input: Reset
    .SHIFTIN1   ('0),           // SHIFTIN1 / SHIFTIN2: 1-bit (each) input: Data input expansion (1-bit each)
    .SHIFTIN2   ('0),
    .T1         ('0),           // T1 - T4: 1-bit (each) input: Parallel 3-state inputs
    .T2         ('0),
    .T3         ('0),
    .T4         ('0),
    .TBYTEIN    ('0),           // 1-bit input: Byte group tristate
    .TCE        ('0)            // 1-bit input: 3-state clock enable
  );


  ODDR #(
    .DDR_CLK_EDGE ("SAME_EDGE"),  // "OPPOSITE_EDGE" or "SAME_EDGE" 
    .INIT         ('0),           // Initial value of Q: 1'b0 or 1'b1
    .SRTYPE       ("SYNC")        // Set/Reset type: "SYNC" or "ASYNC" 
  ) i_ODDR_clk (
    .Q  (io_ser_clk), // 1-bit DDR output
    .C  (ser_clk),    // 1-bit clock input
    .CE ('1),         // 1-bit clock enable input
    .D1 ('1),         // 1-bit data input (positive edge)
    .D2 ('0),         // 1-bit data input (negative edge)
    .R  (!par_rst_n), // 1-bit reset
    .S  ('0)          // 1-bit set
  );

endmodule
