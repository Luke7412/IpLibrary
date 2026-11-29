


module bit_alignement #(
  int TDATA_WIDTH = 8 
)(
  input  logic       aclk,
  input  logic       aresetn,
  input  logic                    s_tvalid,
  input  logic [TDATA_WIDTH-1:0]  s_tdata,
  output logic                    m_tvalid,
  output logic [TDATA_WIDTH-1:0]  m_tdata,

  input  logic [TDATA_WIDTH-1:0] reference,
  input  logic unlock,
  output logic locked
);


  logic [2*TDATA_WIDTH-1:0] accumulator;
  logic [$clog2(TDATA_WIDTH)-1:0] bitslip;


  always_ff @(posedge aclk or negedge aresetn) begin
    if (!aresetn) begin
      locked <= '0;
      bitslip <= TDATA_WIDTH-1;
      m_tvalid <= '0;
      

    end else begin
      m_tvalid <= '0;

      if (s_tvalid) begin
        accumulator <= {s_tdata, accumulator} >> TDATA_WIDTH;

        if (!locked) begin
          if (m_tdata == reference) begin
            locked <= '1;
          end else begin
            bitslip <= (bitslip == 0) ? TDATA_WIDTH-1 : bitslip - 1;
          end

        end else begin
          m_tvalid <= '1;

        end
      end

      if (unlock) begin
        locked <= '0;
        bitslip <= TDATA_WIDTH-1;
      end
    end
  end

  
  assign m_tdata = accumulator >> bitslip;

  
endmodule