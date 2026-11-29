


module serializer_rtl (
  input  logic ser_clk,
  input  logic par_clk,
  input  logic par_rst_n,
  input  logic[7:0] par_data,
  
  output logic io_ser_clk,
  output logic io_ser_data
);


  //----------------------------------------------------------------------------
  logic [2:0] cnt;
  logic [7:0] shift_data;


  //----------------------------------------------------------------------------
  always_ff @(posedge ser_clk or negedge par_rst_n) begin
    if (!par_rst_n) begin
      cnt        <= '0;
      shift_data <= '0;
      io_ser_clk <= '0;
      
    end else begin
      cnt <= cnt + 1;
      shift_data <= cnt == 0 ? par_data : shift_data >> 1;
      io_ser_clk <= !io_ser_clk;
    end
  end


  assign io_ser_data = shift_data[0];

endmodule