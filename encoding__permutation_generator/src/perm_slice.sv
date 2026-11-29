
module slice (
  input  logic [7:0] random,
  input  logic [7:0] max_random,
  input  logic [7:0] index_in,
  output logic [7:0] index_out
);
  
  always_comb begin
    if (index_in < random)
      index_out = max_random + index_in - random;
    else
      index_out = index_in - random;    
  end

endmodule