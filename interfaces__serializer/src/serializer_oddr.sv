

//------------------------------------------------------------------------------
module serializer_oddr (
  input  logic       ser_clk,
  input  logic       par_clk,
  input  logic       par_rst_n,
  input  logic [7:0] par_data,
  
  output logic       io_ser_clk,
  output logic       io_ser_data
);
  

  //----------------------------------------------------------------------------
  logic [1:0] cnt;
  logic [7:0] shift_data;


  //----------------------------------------------------------------------------
  always_ff @(posedge ser_clk or negedge par_rst_n) begin
    if (!par_rst_n) begin
      cnt <= '0;
      shift_data <= '0;
    end else begin
      cnt <= cnt + 1;
      shift_data <= cnt == 0 ? par_data : shift_data >> 2;
    end
  end
  
  
  ODDR #(
    .DDR_CLK_EDGE ("SAME_EDGE"),  // "OPPOSITE_EDGE" or "SAME_EDGE" 
    .INIT         ('0),           // Initial value of Q: 1'b0 or 1'b1
    .SRTYPE       ("SYNC")        // Set/Reset type: "SYNC" or "ASYNC" 
  ) i_ODDR_data (
    .Q  (io_ser_data),    // 1-bit DDR output
    .C  (ser_clk),        // 1-bit clock input
    .CE ('1),             // 1-bit clock enable input
    .D1 (shift_data[0]),  // 1-bit data input (positive edge)
    .D2 (shift_data[1]),  // 1-bit data input (negative edge)
    .R  (!par_rst_n),     // 1-bit reset
    .S  ('0)              // 1-bit set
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
