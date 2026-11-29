
module perm_gen (
  input  logic clk,
  input  logic rst_n,

  input  logic init,
  input  logic next,

  output logic [7:0] index
);
  
  logic [7:0] max_random, max_random_load;
  logic [7:0] index_in;
  logic [7:0] index_out;
  int cycle, cnt_load, cnt;

  logic [7:0] random [10]; 

  always_ff @(posedge clk or negedge rst_n) begin
    if (!rst_n) begin
      index <= '0;

    end else begin
      if (init) begin
        cycle <= 0;
        cnt_load <= 9;

      end else if (next) begin
        cycle      <= cycle + 1;
        cnt_load   <= cnt_load - 1;

        cnt        <= cnt_load; 
        max_random <= cnt_load;
        index_in   <= cycle;
      
      end else if (cnt > 0) begin
        cnt <= cnt - 1;
        max_random <= max_random - 1;
        index_in <= index_out;

      end else begin
      
        index <= index_out;
      end
    end
  end

  assign random = '{1,0,0,0,0,0,0,0,0,0};


  slice i_slice (
    .random      (random[cnt]),
    .max_random  (max_random),
    .index_in    (index_in),
    .index_out   (index_out)
  );


endmodule