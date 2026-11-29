//------------------------------------------------------------------------------


//------------------------------------------------------------------------------
module serializer #(
  parameter string MODE = "rtl"   // can be: "oserdese2", "oddr", "rtl"
)(
  input  logic      ser_clk,
  input  logic      par_clk,
  input  logic      par_rst_n,
  input  logic[7:0] par_data,
  output logic      io_ser_clk,
  output logic      io_ser_data
);
  

  if (MODE == "rtl") begin
    serializer_rtl i_serializer_rtl (.*);


  end else if (MODE == "oddr") begin
    serializer_oddr i_serializer_oddr (.*);

  end else if (MODE == "oserdese2") begin
    serializer_oserdese2 i_serializer_oserdese2 (.*);

  end else begin
    $fatal("Parameter 'mode' must be in ['oserdese2', 'oddr', 'rtl']");
  end


endmodule