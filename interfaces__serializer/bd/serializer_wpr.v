//------------------------------------------------------------------------------


//------------------------------------------------------------------------------
module serializer_wpr #(
  MODE = "rtl"   // can be: "oserdese2", "oddr", "rtl"
)(
  input        ser_clk,
  input        par_clk,
  input        par_rst_n,
  input  [7:0] par_data,
  output       io_ser_clk,
  output       io_ser_data
);
  

  serializer  #(
    .MODE (MODE)
  ) i_serializer (
    .ser_clk      (ser_clk),
    .par_clk      (par_clk),
    .par_rst_n    (par_rst_n),
    .par_data     (par_data),
    .io_ser_clk   (io_ser_clk),
    .io_ser_data  (io_ser_data)
  );


endmodule