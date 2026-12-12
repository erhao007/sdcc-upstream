/* Generated implementation table for the approved LT-2 cycle contract. */
#include <cstdio>
#include <cstdlib>
#include <cstring>
#include <string>

#include "uc251cl.h"
#include "regs51.h"

#define UC251_CYCLE_TABLE_CONTRACT_SHA256 "cd4bb7484d01a53d6ce009bd0cba46f698d43f1476b38f2e1ee2badd2a86139d"

enum uc251_cycle_mode
{
  UC251_FIXED,
  UC251_CONDITIONAL,
  UC251_DIR8
};

struct uc251_cycle_entry
{
  const char *id;
  const char *mnemonic;
  const char *signature;
  unsigned char length;
  enum uc251_cycle_mode mode;
  unsigned char value0;
  unsigned char value1;
  unsigned char dir8_offset;
};

#define UC251_CYCLE_ENTRY(ID, MNEMONIC, SIGNATURE, LENGTH, MODE, VALUE0, VALUE1, DIR8_OFFSET) \
  { ID, MNEMONIC, SIGNATURE, LENGTH, MODE, VALUE0, VALUE1, DIR8_OFFSET }

static const struct uc251_cycle_entry uc251_cycle_table[]= {
  /* cycle-id: add_a_rn */ UC251_CYCLE_ENTRY("add_a_rn", "ADD", "A,R", 2, UC251_FIXED, 2, 2, 0),
  /* cycle-id: add_a_dir8 */ UC251_CYCLE_ENTRY("add_a_dir8", "ADD", "A,DIRECT", 2, UC251_FIXED, 1, 1, 0),
  /* cycle-id: add_a_at_ri */ UC251_CYCLE_ENTRY("add_a_at_ri", "ADD", "A,@RI", 2, UC251_FIXED, 2, 2, 0),
  /* cycle-id: add_a_imm8 */ UC251_CYCLE_ENTRY("add_a_imm8", "ADD", "A,IMM", 2, UC251_FIXED, 1, 1, 0),
  /* cycle-id: add_rm_rm */ UC251_CYCLE_ENTRY("add_rm_rm", "ADD", "R,R", 2, UC251_FIXED, 1, 1, 0),
  /* cycle-id: add_wr_wr */ UC251_CYCLE_ENTRY("add_wr_wr", "ADD", "WR,WR", 2, UC251_FIXED, 1, 1, 0),
  /* cycle-id: add_dr_dr */ UC251_CYCLE_ENTRY("add_dr_dr", "ADD", "DR,DR", 2, UC251_FIXED, 1, 1, 0),
  /* cycle-id: add_rm_imm8 */ UC251_CYCLE_ENTRY("add_rm_imm8", "ADD", "R,IMM", 3, UC251_FIXED, 1, 1, 0),
  /* cycle-id: add_wr_imm16 */ UC251_CYCLE_ENTRY("add_wr_imm16", "ADD", "WR,IMM", 4, UC251_FIXED, 1, 1, 0),
  /* cycle-id: add_dr_imm16_zero */ UC251_CYCLE_ENTRY("add_dr_imm16_zero", "ADD", "DR,IMMZERO", 4, UC251_FIXED, 1, 1, 0),
  /* cycle-id: add_rm_dir8 */ UC251_CYCLE_ENTRY("add_rm_dir8", "ADD", "R,DIRECT", 3, UC251_FIXED, 1, 1, 0),
  /* cycle-id: add_wr_dir8 */ UC251_CYCLE_ENTRY("add_wr_dir8", "ADD", "WR,DIRECT", 3, UC251_DIR8, 1, 2, 2),
  /* cycle-id: add_rm_dir16 */ UC251_CYCLE_ENTRY("add_rm_dir16", "ADD", "R,DIRECT", 4, UC251_FIXED, 1, 1, 0),
  /* cycle-id: add_wr_dir16 */ UC251_CYCLE_ENTRY("add_wr_dir16", "ADD", "WR,DIRECT", 4, UC251_FIXED, 1, 1, 0),
  /* cycle-id: add_rm_at_wr */ UC251_CYCLE_ENTRY("add_rm_at_wr", "ADD", "R,@WR", 3, UC251_FIXED, 1, 1, 0),
  /* cycle-id: add_rm_at_dr */ UC251_CYCLE_ENTRY("add_rm_at_dr", "ADD", "R,@DR", 3, UC251_FIXED, 1, 1, 0),
  /* cycle-id: sub_rm_rm */ UC251_CYCLE_ENTRY("sub_rm_rm", "SUB", "R,R", 2, UC251_FIXED, 1, 1, 0),
  /* cycle-id: sub_wr_wr */ UC251_CYCLE_ENTRY("sub_wr_wr", "SUB", "WR,WR", 2, UC251_FIXED, 1, 1, 0),
  /* cycle-id: sub_dr_dr */ UC251_CYCLE_ENTRY("sub_dr_dr", "SUB", "DR,DR", 2, UC251_FIXED, 1, 1, 0),
  /* cycle-id: sub_rm_imm8 */ UC251_CYCLE_ENTRY("sub_rm_imm8", "SUB", "R,IMM", 3, UC251_FIXED, 1, 1, 0),
  /* cycle-id: sub_wr_imm16 */ UC251_CYCLE_ENTRY("sub_wr_imm16", "SUB", "WR,IMM", 4, UC251_FIXED, 1, 1, 0),
  /* cycle-id: sub_dr_imm16_zero */ UC251_CYCLE_ENTRY("sub_dr_imm16_zero", "SUB", "DR,IMMZERO", 4, UC251_FIXED, 1, 1, 0),
  /* cycle-id: sub_rm_dir8 */ UC251_CYCLE_ENTRY("sub_rm_dir8", "SUB", "R,DIRECT", 3, UC251_FIXED, 1, 1, 0),
  /* cycle-id: sub_wr_dir8 */ UC251_CYCLE_ENTRY("sub_wr_dir8", "SUB", "WR,DIRECT", 3, UC251_DIR8, 1, 2, 2),
  /* cycle-id: sub_rm_dir16 */ UC251_CYCLE_ENTRY("sub_rm_dir16", "SUB", "R,DIRECT", 4, UC251_FIXED, 1, 1, 0),
  /* cycle-id: sub_wr_dir16 */ UC251_CYCLE_ENTRY("sub_wr_dir16", "SUB", "WR,DIRECT", 4, UC251_FIXED, 1, 1, 0),
  /* cycle-id: sub_rm_at_wr */ UC251_CYCLE_ENTRY("sub_rm_at_wr", "SUB", "R,@WR", 3, UC251_FIXED, 1, 1, 0),
  /* cycle-id: sub_rm_at_dr */ UC251_CYCLE_ENTRY("sub_rm_at_dr", "SUB", "R,@DR", 3, UC251_FIXED, 1, 1, 0),
  /* cycle-id: addc_a_rn */ UC251_CYCLE_ENTRY("addc_a_rn", "ADDC", "A,R", 2, UC251_FIXED, 2, 2, 0),
  /* cycle-id: addc_a_dir8 */ UC251_CYCLE_ENTRY("addc_a_dir8", "ADDC", "A,DIRECT", 2, UC251_FIXED, 1, 1, 0),
  /* cycle-id: addc_a_at_ri */ UC251_CYCLE_ENTRY("addc_a_at_ri", "ADDC", "A,@RI", 2, UC251_FIXED, 2, 2, 0),
  /* cycle-id: addc_a_imm8 */ UC251_CYCLE_ENTRY("addc_a_imm8", "ADDC", "A,IMM", 2, UC251_FIXED, 1, 1, 0),
  /* cycle-id: subb_a_rn */ UC251_CYCLE_ENTRY("subb_a_rn", "SUBB", "A,R", 2, UC251_FIXED, 2, 2, 0),
  /* cycle-id: subb_a_dir8 */ UC251_CYCLE_ENTRY("subb_a_dir8", "SUBB", "A,DIRECT", 2, UC251_FIXED, 1, 1, 0),
  /* cycle-id: subb_a_at_ri */ UC251_CYCLE_ENTRY("subb_a_at_ri", "SUBB", "A,@RI", 2, UC251_FIXED, 2, 2, 0),
  /* cycle-id: subb_a_imm8 */ UC251_CYCLE_ENTRY("subb_a_imm8", "SUBB", "A,IMM", 2, UC251_FIXED, 1, 1, 0),
  /* cycle-id: cmp_rm_rm */ UC251_CYCLE_ENTRY("cmp_rm_rm", "CMP", "R,R", 2, UC251_FIXED, 1, 1, 0),
  /* cycle-id: cmp_wr_wr */ UC251_CYCLE_ENTRY("cmp_wr_wr", "CMP", "WR,WR", 2, UC251_FIXED, 1, 1, 0),
  /* cycle-id: cmp_dr_dr */ UC251_CYCLE_ENTRY("cmp_dr_dr", "CMP", "DR,DR", 2, UC251_FIXED, 1, 1, 0),
  /* cycle-id: cmp_rm_imm8 */ UC251_CYCLE_ENTRY("cmp_rm_imm8", "CMP", "R,IMM", 3, UC251_FIXED, 1, 1, 0),
  /* cycle-id: cmp_wr_imm16 */ UC251_CYCLE_ENTRY("cmp_wr_imm16", "CMP", "WR,IMM", 4, UC251_FIXED, 1, 1, 0),
  /* cycle-id: cmp_dr_imm16_zero */ UC251_CYCLE_ENTRY("cmp_dr_imm16_zero", "CMP", "DR,IMMZERO", 4, UC251_FIXED, 1, 1, 0),
  /* cycle-id: cmp_dr_imm16_one */ UC251_CYCLE_ENTRY("cmp_dr_imm16_one", "CMP", "DR,IMMONE", 4, UC251_FIXED, 1, 1, 0),
  /* cycle-id: cmp_rm_dir8 */ UC251_CYCLE_ENTRY("cmp_rm_dir8", "CMP", "R,DIRECT", 3, UC251_FIXED, 1, 1, 0),
  /* cycle-id: cmp_wr_dir8 */ UC251_CYCLE_ENTRY("cmp_wr_dir8", "CMP", "WR,DIRECT", 3, UC251_DIR8, 1, 2, 2),
  /* cycle-id: cmp_rm_dir16 */ UC251_CYCLE_ENTRY("cmp_rm_dir16", "CMP", "R,DIRECT", 4, UC251_FIXED, 1, 1, 0),
  /* cycle-id: cmp_wr_dir16 */ UC251_CYCLE_ENTRY("cmp_wr_dir16", "CMP", "WR,DIRECT", 4, UC251_FIXED, 1, 1, 0),
  /* cycle-id: cmp_rm_at_wr */ UC251_CYCLE_ENTRY("cmp_rm_at_wr", "CMP", "R,@WR", 3, UC251_FIXED, 1, 1, 0),
  /* cycle-id: cmp_rm_at_dr */ UC251_CYCLE_ENTRY("cmp_rm_at_dr", "CMP", "R,@DR", 3, UC251_FIXED, 1, 1, 0),
  /* cycle-id: inc_a */ UC251_CYCLE_ENTRY("inc_a", "INC", "A", 1, UC251_FIXED, 1, 1, 0),
  /* cycle-id: inc_rn */ UC251_CYCLE_ENTRY("inc_rn", "INC", "R", 2, UC251_FIXED, 2, 2, 0),
  /* cycle-id: inc_dir8 */ UC251_CYCLE_ENTRY("inc_dir8", "INC", "DIRECT", 2, UC251_FIXED, 1, 1, 0),
  /* cycle-id: inc_at_ri */ UC251_CYCLE_ENTRY("inc_at_ri", "INC", "@RI", 2, UC251_FIXED, 2, 2, 0),
  /* cycle-id: inc_rm_short */ UC251_CYCLE_ENTRY("inc_rm_short", "INC", "R,IMM", 2, UC251_FIXED, 1, 1, 0),
  /* cycle-id: inc_wr_short */ UC251_CYCLE_ENTRY("inc_wr_short", "INC", "WR,IMM", 2, UC251_FIXED, 1, 1, 0),
  /* cycle-id: inc_dr_short */ UC251_CYCLE_ENTRY("inc_dr_short", "INC", "DR,IMM", 2, UC251_FIXED, 1, 1, 0),
  /* cycle-id: dec_a */ UC251_CYCLE_ENTRY("dec_a", "DEC", "A", 1, UC251_FIXED, 1, 1, 0),
  /* cycle-id: dec_rn */ UC251_CYCLE_ENTRY("dec_rn", "DEC", "R", 2, UC251_FIXED, 2, 2, 0),
  /* cycle-id: dec_dir8 */ UC251_CYCLE_ENTRY("dec_dir8", "DEC", "DIRECT", 2, UC251_FIXED, 1, 1, 0),
  /* cycle-id: dec_at_ri */ UC251_CYCLE_ENTRY("dec_at_ri", "DEC", "@RI", 2, UC251_FIXED, 2, 2, 0),
  /* cycle-id: dec_rm_short */ UC251_CYCLE_ENTRY("dec_rm_short", "DEC", "R,IMM", 2, UC251_FIXED, 1, 1, 0),
  /* cycle-id: dec_wr_short */ UC251_CYCLE_ENTRY("dec_wr_short", "DEC", "WR,IMM", 2, UC251_FIXED, 1, 1, 0),
  /* cycle-id: dec_dr_short */ UC251_CYCLE_ENTRY("dec_dr_short", "DEC", "DR,IMM", 2, UC251_FIXED, 1, 1, 0),
  /* cycle-id: inc_dptr */ UC251_CYCLE_ENTRY("inc_dptr", "INC", "DPTR", 1, UC251_FIXED, 1, 1, 0),
  /* cycle-id: mul_ab */ UC251_CYCLE_ENTRY("mul_ab", "MUL", "AB", 1, UC251_FIXED, 1, 1, 0),
  /* cycle-id: mul_rm_rm */ UC251_CYCLE_ENTRY("mul_rm_rm", "MUL", "R,R", 2, UC251_FIXED, 1, 1, 0),
  /* cycle-id: mul_wr_wr */ UC251_CYCLE_ENTRY("mul_wr_wr", "MUL", "WR,WR", 2, UC251_FIXED, 1, 1, 0),
  /* cycle-id: div_ab */ UC251_CYCLE_ENTRY("div_ab", "DIV", "AB", 1, UC251_FIXED, 6, 6, 0),
  /* cycle-id: div_rm_rm */ UC251_CYCLE_ENTRY("div_rm_rm", "DIV", "R,R", 2, UC251_FIXED, 6, 6, 0),
  /* cycle-id: div_wr_wr */ UC251_CYCLE_ENTRY("div_wr_wr", "DIV", "WR,WR", 2, UC251_FIXED, 10, 10, 0),
  /* cycle-id: da_a */ UC251_CYCLE_ENTRY("da_a", "DA", "A", 1, UC251_FIXED, 3, 3, 0),
  /* cycle-id: orl_a_rn */ UC251_CYCLE_ENTRY("orl_a_rn", "ORL", "A,R", 2, UC251_FIXED, 2, 2, 0),
  /* cycle-id: orl_a_dir8 */ UC251_CYCLE_ENTRY("orl_a_dir8", "ORL", "A,DIRECT", 2, UC251_FIXED, 1, 1, 0),
  /* cycle-id: orl_a_at_ri */ UC251_CYCLE_ENTRY("orl_a_at_ri", "ORL", "A,@RI", 2, UC251_FIXED, 2, 2, 0),
  /* cycle-id: orl_a_imm8 */ UC251_CYCLE_ENTRY("orl_a_imm8", "ORL", "A,IMM", 2, UC251_FIXED, 1, 1, 0),
  /* cycle-id: orl_dir8_a */ UC251_CYCLE_ENTRY("orl_dir8_a", "ORL", "DIRECT,A", 2, UC251_FIXED, 1, 1, 0),
  /* cycle-id: orl_dir8_imm8 */ UC251_CYCLE_ENTRY("orl_dir8_imm8", "ORL", "DIRECT,IMM", 3, UC251_FIXED, 1, 1, 0),
  /* cycle-id: orl_rm_rm */ UC251_CYCLE_ENTRY("orl_rm_rm", "ORL", "R,R", 2, UC251_FIXED, 1, 1, 0),
  /* cycle-id: orl_wr_wr */ UC251_CYCLE_ENTRY("orl_wr_wr", "ORL", "WR,WR", 2, UC251_FIXED, 1, 1, 0),
  /* cycle-id: orl_rm_imm8 */ UC251_CYCLE_ENTRY("orl_rm_imm8", "ORL", "R,IMM", 3, UC251_FIXED, 1, 1, 0),
  /* cycle-id: orl_wr_imm16 */ UC251_CYCLE_ENTRY("orl_wr_imm16", "ORL", "WR,IMM", 4, UC251_FIXED, 1, 1, 0),
  /* cycle-id: orl_rm_dir8 */ UC251_CYCLE_ENTRY("orl_rm_dir8", "ORL", "R,DIRECT", 3, UC251_FIXED, 1, 1, 0),
  /* cycle-id: orl_wr_dir8 */ UC251_CYCLE_ENTRY("orl_wr_dir8", "ORL", "WR,DIRECT", 3, UC251_DIR8, 1, 2, 2),
  /* cycle-id: orl_rm_dir16 */ UC251_CYCLE_ENTRY("orl_rm_dir16", "ORL", "R,DIRECT", 4, UC251_FIXED, 1, 1, 0),
  /* cycle-id: orl_wr_dir16 */ UC251_CYCLE_ENTRY("orl_wr_dir16", "ORL", "WR,DIRECT", 4, UC251_FIXED, 1, 1, 0),
  /* cycle-id: orl_rm_at_wr */ UC251_CYCLE_ENTRY("orl_rm_at_wr", "ORL", "R,@WR", 3, UC251_FIXED, 1, 1, 0),
  /* cycle-id: orl_rm_at_dr */ UC251_CYCLE_ENTRY("orl_rm_at_dr", "ORL", "R,@DR", 3, UC251_FIXED, 1, 1, 0),
  /* cycle-id: anl_a_rn */ UC251_CYCLE_ENTRY("anl_a_rn", "ANL", "A,R", 2, UC251_FIXED, 2, 2, 0),
  /* cycle-id: anl_a_dir8 */ UC251_CYCLE_ENTRY("anl_a_dir8", "ANL", "A,DIRECT", 2, UC251_FIXED, 1, 1, 0),
  /* cycle-id: anl_a_at_ri */ UC251_CYCLE_ENTRY("anl_a_at_ri", "ANL", "A,@RI", 2, UC251_FIXED, 2, 2, 0),
  /* cycle-id: anl_a_imm8 */ UC251_CYCLE_ENTRY("anl_a_imm8", "ANL", "A,IMM", 2, UC251_FIXED, 1, 1, 0),
  /* cycle-id: anl_dir8_a */ UC251_CYCLE_ENTRY("anl_dir8_a", "ANL", "DIRECT,A", 2, UC251_FIXED, 1, 1, 0),
  /* cycle-id: anl_dir8_imm8 */ UC251_CYCLE_ENTRY("anl_dir8_imm8", "ANL", "DIRECT,IMM", 3, UC251_FIXED, 1, 1, 0),
  /* cycle-id: anl_rm_rm */ UC251_CYCLE_ENTRY("anl_rm_rm", "ANL", "R,R", 2, UC251_FIXED, 1, 1, 0),
  /* cycle-id: anl_wr_wr */ UC251_CYCLE_ENTRY("anl_wr_wr", "ANL", "WR,WR", 2, UC251_FIXED, 1, 1, 0),
  /* cycle-id: anl_rm_imm8 */ UC251_CYCLE_ENTRY("anl_rm_imm8", "ANL", "R,IMM", 3, UC251_FIXED, 1, 1, 0),
  /* cycle-id: anl_wr_imm16 */ UC251_CYCLE_ENTRY("anl_wr_imm16", "ANL", "WR,IMM", 4, UC251_FIXED, 1, 1, 0),
  /* cycle-id: anl_rm_dir8 */ UC251_CYCLE_ENTRY("anl_rm_dir8", "ANL", "R,DIRECT", 3, UC251_FIXED, 1, 1, 0),
  /* cycle-id: anl_wr_dir8 */ UC251_CYCLE_ENTRY("anl_wr_dir8", "ANL", "WR,DIRECT", 3, UC251_DIR8, 1, 2, 2),
  /* cycle-id: anl_rm_dir16 */ UC251_CYCLE_ENTRY("anl_rm_dir16", "ANL", "R,DIRECT", 4, UC251_FIXED, 1, 1, 0),
  /* cycle-id: anl_wr_dir16 */ UC251_CYCLE_ENTRY("anl_wr_dir16", "ANL", "WR,DIRECT", 4, UC251_FIXED, 1, 1, 0),
  /* cycle-id: anl_rm_at_wr */ UC251_CYCLE_ENTRY("anl_rm_at_wr", "ANL", "R,@WR", 3, UC251_FIXED, 1, 1, 0),
  /* cycle-id: anl_rm_at_dr */ UC251_CYCLE_ENTRY("anl_rm_at_dr", "ANL", "R,@DR", 3, UC251_FIXED, 1, 1, 0),
  /* cycle-id: xrl_a_rn */ UC251_CYCLE_ENTRY("xrl_a_rn", "XRL", "A,R", 2, UC251_FIXED, 2, 2, 0),
  /* cycle-id: xrl_a_dir8 */ UC251_CYCLE_ENTRY("xrl_a_dir8", "XRL", "A,DIRECT", 2, UC251_FIXED, 1, 1, 0),
  /* cycle-id: xrl_a_at_ri */ UC251_CYCLE_ENTRY("xrl_a_at_ri", "XRL", "A,@RI", 2, UC251_FIXED, 2, 2, 0),
  /* cycle-id: xrl_a_imm8 */ UC251_CYCLE_ENTRY("xrl_a_imm8", "XRL", "A,IMM", 2, UC251_FIXED, 1, 1, 0),
  /* cycle-id: xrl_dir8_a */ UC251_CYCLE_ENTRY("xrl_dir8_a", "XRL", "DIRECT,A", 2, UC251_FIXED, 1, 1, 0),
  /* cycle-id: xrl_dir8_imm8 */ UC251_CYCLE_ENTRY("xrl_dir8_imm8", "XRL", "DIRECT,IMM", 3, UC251_FIXED, 1, 1, 0),
  /* cycle-id: xrl_rm_rm */ UC251_CYCLE_ENTRY("xrl_rm_rm", "XRL", "R,R", 2, UC251_FIXED, 1, 1, 0),
  /* cycle-id: xrl_wr_wr */ UC251_CYCLE_ENTRY("xrl_wr_wr", "XRL", "WR,WR", 2, UC251_FIXED, 1, 1, 0),
  /* cycle-id: xrl_rm_imm8 */ UC251_CYCLE_ENTRY("xrl_rm_imm8", "XRL", "R,IMM", 3, UC251_FIXED, 1, 1, 0),
  /* cycle-id: xrl_wr_imm16 */ UC251_CYCLE_ENTRY("xrl_wr_imm16", "XRL", "WR,IMM", 4, UC251_FIXED, 1, 1, 0),
  /* cycle-id: xrl_rm_dir8 */ UC251_CYCLE_ENTRY("xrl_rm_dir8", "XRL", "R,DIRECT", 3, UC251_FIXED, 1, 1, 0),
  /* cycle-id: xrl_wr_dir8 */ UC251_CYCLE_ENTRY("xrl_wr_dir8", "XRL", "WR,DIRECT", 3, UC251_DIR8, 1, 2, 2),
  /* cycle-id: xrl_rm_dir16 */ UC251_CYCLE_ENTRY("xrl_rm_dir16", "XRL", "R,DIRECT", 4, UC251_FIXED, 1, 1, 0),
  /* cycle-id: xrl_wr_dir16 */ UC251_CYCLE_ENTRY("xrl_wr_dir16", "XRL", "WR,DIRECT", 4, UC251_FIXED, 1, 1, 0),
  /* cycle-id: xrl_rm_at_wr */ UC251_CYCLE_ENTRY("xrl_rm_at_wr", "XRL", "R,@WR", 3, UC251_FIXED, 1, 1, 0),
  /* cycle-id: xrl_rm_at_dr */ UC251_CYCLE_ENTRY("xrl_rm_at_dr", "XRL", "R,@DR", 3, UC251_FIXED, 1, 1, 0),
  /* cycle-id: clr_a */ UC251_CYCLE_ENTRY("clr_a", "CLR", "A", 1, UC251_FIXED, 1, 1, 0),
  /* cycle-id: cpl_a */ UC251_CYCLE_ENTRY("cpl_a", "CPL", "A", 1, UC251_FIXED, 1, 1, 0),
  /* cycle-id: rl_a */ UC251_CYCLE_ENTRY("rl_a", "RL", "A", 1, UC251_FIXED, 1, 1, 0),
  /* cycle-id: rlc_a */ UC251_CYCLE_ENTRY("rlc_a", "RLC", "A", 1, UC251_FIXED, 1, 1, 0),
  /* cycle-id: rr_a */ UC251_CYCLE_ENTRY("rr_a", "RR", "A", 1, UC251_FIXED, 1, 1, 0),
  /* cycle-id: rrc_a */ UC251_CYCLE_ENTRY("rrc_a", "RRC", "A", 1, UC251_FIXED, 1, 1, 0),
  /* cycle-id: sra_rm */ UC251_CYCLE_ENTRY("sra_rm", "SRA", "R", 2, UC251_FIXED, 1, 1, 0),
  /* cycle-id: sra_wr */ UC251_CYCLE_ENTRY("sra_wr", "SRA", "WR", 2, UC251_FIXED, 1, 1, 0),
  /* cycle-id: srl_rm */ UC251_CYCLE_ENTRY("srl_rm", "SRL", "R", 2, UC251_FIXED, 1, 1, 0),
  /* cycle-id: srl_wr */ UC251_CYCLE_ENTRY("srl_wr", "SRL", "WR", 2, UC251_FIXED, 1, 1, 0),
  /* cycle-id: sll_rm */ UC251_CYCLE_ENTRY("sll_rm", "SLL", "R", 2, UC251_FIXED, 1, 1, 0),
  /* cycle-id: sll_wr */ UC251_CYCLE_ENTRY("sll_wr", "SLL", "WR", 2, UC251_FIXED, 1, 1, 0),
  /* cycle-id: swap_a */ UC251_CYCLE_ENTRY("swap_a", "SWAP", "A", 1, UC251_FIXED, 1, 1, 0),
  /* cycle-id: mov_a_rn */ UC251_CYCLE_ENTRY("mov_a_rn", "MOV", "A,R", 2, UC251_FIXED, 2, 2, 0),
  /* cycle-id: mov_a_dir8 */ UC251_CYCLE_ENTRY("mov_a_dir8", "MOV", "A,DIRECT", 2, UC251_FIXED, 1, 1, 0),
  /* cycle-id: mov_a_at_ri */ UC251_CYCLE_ENTRY("mov_a_at_ri", "MOV", "A,@RI", 2, UC251_FIXED, 2, 2, 0),
  /* cycle-id: mov_a_imm8 */ UC251_CYCLE_ENTRY("mov_a_imm8", "MOV", "A,IMM", 2, UC251_FIXED, 1, 1, 0),
  /* cycle-id: mov_rn_a */ UC251_CYCLE_ENTRY("mov_rn_a", "MOV", "R,A", 2, UC251_FIXED, 2, 2, 0),
  /* cycle-id: mov_rn_dir8 */ UC251_CYCLE_ENTRY("mov_rn_dir8", "MOV", "RN,DIRECT", 3, UC251_FIXED, 1, 1, 0),
  /* cycle-id: mov_rn_imm8 */ UC251_CYCLE_ENTRY("mov_rn_imm8", "MOV", "RN,IMM", 3, UC251_FIXED, 1, 1, 0),
  /* cycle-id: mov_dir8_a */ UC251_CYCLE_ENTRY("mov_dir8_a", "MOV", "DIRECT,A", 2, UC251_FIXED, 1, 1, 0),
  /* cycle-id: mov_dir8_rn */ UC251_CYCLE_ENTRY("mov_dir8_rn", "MOV", "DIRECT,RN", 3, UC251_FIXED, 1, 1, 0),
  /* cycle-id: mov_dir8_dir8 */ UC251_CYCLE_ENTRY("mov_dir8_dir8", "MOV", "DIRECT,DIRECT", 3, UC251_FIXED, 1, 1, 0),
  /* cycle-id: mov_dir8_at_ri */ UC251_CYCLE_ENTRY("mov_dir8_at_ri", "MOV", "DIRECT,@RI", 3, UC251_FIXED, 2, 2, 0),
  /* cycle-id: mov_dir8_imm8 */ UC251_CYCLE_ENTRY("mov_dir8_imm8", "MOV", "DIRECT,IMM", 3, UC251_FIXED, 1, 1, 0),
  /* cycle-id: mov_at_ri_a */ UC251_CYCLE_ENTRY("mov_at_ri_a", "MOV", "@RI,A", 2, UC251_FIXED, 2, 2, 0),
  /* cycle-id: mov_at_ri_dir8 */ UC251_CYCLE_ENTRY("mov_at_ri_dir8", "MOV", "@RI,DIRECT", 3, UC251_FIXED, 2, 2, 0),
  /* cycle-id: mov_at_ri_imm8 */ UC251_CYCLE_ENTRY("mov_at_ri_imm8", "MOV", "@RI,IMM", 3, UC251_FIXED, 2, 2, 0),
  /* cycle-id: mov_dptr_imm16 */ UC251_CYCLE_ENTRY("mov_dptr_imm16", "MOV", "DPTR,IMM", 3, UC251_FIXED, 1, 1, 0),
  /* cycle-id: mov_rm_rm */ UC251_CYCLE_ENTRY("mov_rm_rm", "MOV", "R,R", 2, UC251_FIXED, 1, 1, 0),
  /* cycle-id: mov_wr_wr */ UC251_CYCLE_ENTRY("mov_wr_wr", "MOV", "WR,WR", 2, UC251_FIXED, 1, 1, 0),
  /* cycle-id: mov_dr_dr */ UC251_CYCLE_ENTRY("mov_dr_dr", "MOV", "DR,DR", 2, UC251_FIXED, 1, 1, 0),
  /* cycle-id: mov_rm_imm8 */ UC251_CYCLE_ENTRY("mov_rm_imm8", "MOV", "RM,IMM", 3, UC251_FIXED, 1, 1, 0),
  /* cycle-id: mov_wr_imm16 */ UC251_CYCLE_ENTRY("mov_wr_imm16", "MOV", "WR,IMM", 4, UC251_FIXED, 1, 1, 0),
  /* cycle-id: mov_dr_imm16_zero */ UC251_CYCLE_ENTRY("mov_dr_imm16_zero", "MOV", "DR,IMMZERO", 4, UC251_FIXED, 1, 1, 0),
  /* cycle-id: mov_dr_imm16_one */ UC251_CYCLE_ENTRY("mov_dr_imm16_one", "MOV", "DR,IMMONE", 4, UC251_FIXED, 1, 1, 0),
  /* cycle-id: mov_dr_dir8 */ UC251_CYCLE_ENTRY("mov_dr_dir8", "MOV", "DR,DIRECT", 3, UC251_DIR8, 1, 4, 2),
  /* cycle-id: mov_dr_dir16 */ UC251_CYCLE_ENTRY("mov_dr_dir16", "MOV", "DR,DIRECT", 4, UC251_FIXED, 1, 1, 0),
  /* cycle-id: mov_rm_dir8 */ UC251_CYCLE_ENTRY("mov_rm_dir8", "MOV", "RM,DIRECT", 3, UC251_FIXED, 1, 1, 0),
  /* cycle-id: mov_wr_dir8 */ UC251_CYCLE_ENTRY("mov_wr_dir8", "MOV", "WR,DIRECT", 3, UC251_DIR8, 1, 2, 2),
  /* cycle-id: mov_rm_dir16 */ UC251_CYCLE_ENTRY("mov_rm_dir16", "MOV", "R,DIRECT", 4, UC251_FIXED, 1, 1, 0),
  /* cycle-id: mov_wr_dir16 */ UC251_CYCLE_ENTRY("mov_wr_dir16", "MOV", "WR,DIRECT", 4, UC251_FIXED, 1, 1, 0),
  /* cycle-id: mov_rm_at_wr */ UC251_CYCLE_ENTRY("mov_rm_at_wr", "MOV", "R,@WR", 3, UC251_FIXED, 1, 1, 0),
  /* cycle-id: mov_rm_at_dr */ UC251_CYCLE_ENTRY("mov_rm_at_dr", "MOV", "R,@DR", 3, UC251_FIXED, 1, 1, 0),
  /* cycle-id: mov_wr_at_wr */ UC251_CYCLE_ENTRY("mov_wr_at_wr", "MOV", "WR,@WR", 3, UC251_FIXED, 1, 1, 0),
  /* cycle-id: mov_wr_at_dr */ UC251_CYCLE_ENTRY("mov_wr_at_dr", "MOV", "WR,@DR", 3, UC251_FIXED, 1, 1, 0),
  /* cycle-id: mov_dir8_rm */ UC251_CYCLE_ENTRY("mov_dir8_rm", "MOV", "DIRECT,RM", 3, UC251_FIXED, 1, 1, 0),
  /* cycle-id: mov_dir8_wr */ UC251_CYCLE_ENTRY("mov_dir8_wr", "MOV", "DIRECT,WR", 3, UC251_FIXED, 1, 1, 0),
  /* cycle-id: mov_dir16_rm */ UC251_CYCLE_ENTRY("mov_dir16_rm", "MOV", "DIRECT,R", 4, UC251_FIXED, 1, 1, 0),
  /* cycle-id: mov_dir16_wr */ UC251_CYCLE_ENTRY("mov_dir16_wr", "MOV", "DIRECT,WR", 4, UC251_FIXED, 1, 1, 0),
  /* cycle-id: mov_at_wr_rm */ UC251_CYCLE_ENTRY("mov_at_wr_rm", "MOV", "@WR,R", 3, UC251_FIXED, 1, 1, 0),
  /* cycle-id: mov_at_dr_rm */ UC251_CYCLE_ENTRY("mov_at_dr_rm", "MOV", "@DR,R", 3, UC251_FIXED, 1, 1, 0),
  /* cycle-id: mov_at_wr_wr */ UC251_CYCLE_ENTRY("mov_at_wr_wr", "MOV", "@WR,WR", 3, UC251_FIXED, 1, 1, 0),
  /* cycle-id: mov_at_dr_wr */ UC251_CYCLE_ENTRY("mov_at_dr_wr", "MOV", "@DR,WR", 3, UC251_FIXED, 1, 1, 0),
  /* cycle-id: mov_dir8_dr */ UC251_CYCLE_ENTRY("mov_dir8_dr", "MOV", "DIRECT,DR", 3, UC251_FIXED, 1, 1, 0),
  /* cycle-id: mov_dir16_dr */ UC251_CYCLE_ENTRY("mov_dir16_dr", "MOV", "DIRECT,DR", 4, UC251_FIXED, 1, 1, 0),
  /* cycle-id: mov_rm_idx_wr */ UC251_CYCLE_ENTRY("mov_rm_idx_wr", "MOV", "R,@WR+DIS", 4, UC251_FIXED, 1, 1, 0),
  /* cycle-id: mov_wr_idx_wr */ UC251_CYCLE_ENTRY("mov_wr_idx_wr", "MOV", "WR,@WR+DIS", 4, UC251_FIXED, 1, 1, 0),
  /* cycle-id: mov_rm_idx_dr */ UC251_CYCLE_ENTRY("mov_rm_idx_dr", "MOV", "R,@DR+DIS", 4, UC251_FIXED, 1, 1, 0),
  /* cycle-id: mov_wr_idx_dr */ UC251_CYCLE_ENTRY("mov_wr_idx_dr", "MOV", "WR,@DR+DIS", 4, UC251_FIXED, 1, 1, 0),
  /* cycle-id: mov_idx_wr_rm */ UC251_CYCLE_ENTRY("mov_idx_wr_rm", "MOV", "@WR+DIS,R", 4, UC251_FIXED, 1, 1, 0),
  /* cycle-id: mov_idx_wr_wr */ UC251_CYCLE_ENTRY("mov_idx_wr_wr", "MOV", "@WR+DIS,WR", 4, UC251_FIXED, 1, 1, 0),
  /* cycle-id: mov_idx_dr_rm */ UC251_CYCLE_ENTRY("mov_idx_dr_rm", "MOV", "@DR+DIS,R", 4, UC251_FIXED, 1, 1, 0),
  /* cycle-id: mov_idx_dr_wr */ UC251_CYCLE_ENTRY("mov_idx_dr_wr", "MOV", "@DR+DIS,WR", 4, UC251_FIXED, 1, 1, 0),
  /* cycle-id: movh_dr_imm16 */ UC251_CYCLE_ENTRY("movh_dr_imm16", "MOVH", "DR,IMM", 4, UC251_FIXED, 1, 1, 0),
  /* cycle-id: movs_wr_rm */ UC251_CYCLE_ENTRY("movs_wr_rm", "MOVS", "WR,R", 2, UC251_FIXED, 1, 1, 0),
  /* cycle-id: movz_wr_rm */ UC251_CYCLE_ENTRY("movz_wr_rm", "MOVZ", "WR,R", 2, UC251_FIXED, 1, 1, 0),
  /* cycle-id: movc_a_at_a_dptr */ UC251_CYCLE_ENTRY("movc_a_at_a_dptr", "MOVC", "A,@A+DPTR", 1, UC251_FIXED, 4, 4, 0),
  /* cycle-id: movc_a_at_a_pc */ UC251_CYCLE_ENTRY("movc_a_at_a_pc", "MOVC", "A,@A+PC", 1, UC251_FIXED, 3, 3, 0),
  /* cycle-id: movx_a_at_ri */ UC251_CYCLE_ENTRY("movx_a_at_ri", "MOVX", "A,@RI", 1, UC251_FIXED, 3, 3, 0),
  /* cycle-id: movx_a_at_dptr */ UC251_CYCLE_ENTRY("movx_a_at_dptr", "MOVX", "A,@DPTR", 1, UC251_FIXED, 3, 3, 0),
  /* cycle-id: movx_at_ri_a */ UC251_CYCLE_ENTRY("movx_at_ri_a", "MOVX", "@RI,A", 1, UC251_FIXED, 2, 2, 0),
  /* cycle-id: movx_at_dptr_a */ UC251_CYCLE_ENTRY("movx_at_dptr_a", "MOVX", "@DPTR,A", 1, UC251_FIXED, 2, 2, 0),
  /* cycle-id: xch_a_rn */ UC251_CYCLE_ENTRY("xch_a_rn", "XCH", "A,R", 2, UC251_FIXED, 2, 2, 0),
  /* cycle-id: xch_a_dir8 */ UC251_CYCLE_ENTRY("xch_a_dir8", "XCH", "A,DIRECT", 2, UC251_FIXED, 1, 1, 0),
  /* cycle-id: xch_a_at_ri */ UC251_CYCLE_ENTRY("xch_a_at_ri", "XCH", "A,@RI", 2, UC251_FIXED, 2, 2, 0),
  /* cycle-id: xchd_a_at_ri */ UC251_CYCLE_ENTRY("xchd_a_at_ri", "XCHD", "A,@RI", 2, UC251_FIXED, 2, 2, 0),
  /* cycle-id: push_dir8 */ UC251_CYCLE_ENTRY("push_dir8", "PUSH", "DIRECT", 2, UC251_FIXED, 1, 1, 0),
  /* cycle-id: push_imm8 */ UC251_CYCLE_ENTRY("push_imm8", "PUSH", "IMM", 3, UC251_FIXED, 1, 1, 0),
  /* cycle-id: push_imm16 */ UC251_CYCLE_ENTRY("push_imm16", "PUSH", "IMM", 4, UC251_FIXED, 1, 1, 0),
  /* cycle-id: push_rm */ UC251_CYCLE_ENTRY("push_rm", "PUSH", "R", 2, UC251_FIXED, 1, 1, 0),
  /* cycle-id: push_wr */ UC251_CYCLE_ENTRY("push_wr", "PUSH", "WR", 2, UC251_FIXED, 1, 1, 0),
  /* cycle-id: push_dr */ UC251_CYCLE_ENTRY("push_dr", "PUSH", "DR", 2, UC251_FIXED, 1, 1, 0),
  /* cycle-id: pop_dir8 */ UC251_CYCLE_ENTRY("pop_dir8", "POP", "DIRECT", 2, UC251_FIXED, 1, 1, 0),
  /* cycle-id: pop_rm */ UC251_CYCLE_ENTRY("pop_rm", "POP", "R", 2, UC251_FIXED, 1, 1, 0),
  /* cycle-id: pop_wr */ UC251_CYCLE_ENTRY("pop_wr", "POP", "WR", 2, UC251_FIXED, 1, 1, 0),
  /* cycle-id: pop_dr */ UC251_CYCLE_ENTRY("pop_dr", "POP", "DR", 2, UC251_FIXED, 1, 1, 0),
  /* cycle-id: clr_cy */ UC251_CYCLE_ENTRY("clr_cy", "CLR", "CY", 1, UC251_FIXED, 1, 1, 0),
  /* cycle-id: clr_bit51 */ UC251_CYCLE_ENTRY("clr_bit51", "CLR", "DIRECT", 2, UC251_FIXED, 1, 1, 0),
  /* cycle-id: clr_bit */ UC251_CYCLE_ENTRY("clr_bit", "CLR", "DIRECT", 3, UC251_FIXED, 1, 1, 0),
  /* cycle-id: setb_cy */ UC251_CYCLE_ENTRY("setb_cy", "SETB", "CY", 1, UC251_FIXED, 1, 1, 0),
  /* cycle-id: setb_bit51 */ UC251_CYCLE_ENTRY("setb_bit51", "SETB", "DIRECT", 2, UC251_FIXED, 1, 1, 0),
  /* cycle-id: setb_bit */ UC251_CYCLE_ENTRY("setb_bit", "SETB", "DIRECT", 3, UC251_FIXED, 1, 1, 0),
  /* cycle-id: cpl_cy */ UC251_CYCLE_ENTRY("cpl_cy", "CPL", "CY", 1, UC251_FIXED, 1, 1, 0),
  /* cycle-id: cpl_bit51 */ UC251_CYCLE_ENTRY("cpl_bit51", "CPL", "DIRECT", 2, UC251_FIXED, 1, 1, 0),
  /* cycle-id: cpl_bit */ UC251_CYCLE_ENTRY("cpl_bit", "CPL", "DIRECT", 3, UC251_FIXED, 1, 1, 0),
  /* cycle-id: anl_cy_bit51 */ UC251_CYCLE_ENTRY("anl_cy_bit51", "ANL", "CY,DIRECT", 2, UC251_FIXED, 1, 1, 0),
  /* cycle-id: anl_cy_bit */ UC251_CYCLE_ENTRY("anl_cy_bit", "ANL", "CY,DIRECT", 3, UC251_FIXED, 1, 1, 0),
  /* cycle-id: anl_cy_not_bit51 */ UC251_CYCLE_ENTRY("anl_cy_not_bit51", "ANL", "CY,/BIT", 2, UC251_FIXED, 1, 1, 0),
  /* cycle-id: anl_cy_not_bit */ UC251_CYCLE_ENTRY("anl_cy_not_bit", "ANL", "CY,/BIT", 3, UC251_FIXED, 1, 1, 0),
  /* cycle-id: orl_cy_bit51 */ UC251_CYCLE_ENTRY("orl_cy_bit51", "ORL", "CY,DIRECT", 2, UC251_FIXED, 1, 1, 0),
  /* cycle-id: orl_cy_bit */ UC251_CYCLE_ENTRY("orl_cy_bit", "ORL", "CY,DIRECT", 3, UC251_FIXED, 1, 1, 0),
  /* cycle-id: orl_cy_not_bit51 */ UC251_CYCLE_ENTRY("orl_cy_not_bit51", "ORL", "CY,/BIT", 2, UC251_FIXED, 1, 1, 0),
  /* cycle-id: orl_cy_not_bit */ UC251_CYCLE_ENTRY("orl_cy_not_bit", "ORL", "CY,/BIT", 3, UC251_FIXED, 1, 1, 0),
  /* cycle-id: mov_cy_bit51 */ UC251_CYCLE_ENTRY("mov_cy_bit51", "MOV", "CY,DIRECT", 2, UC251_FIXED, 1, 1, 0),
  /* cycle-id: mov_cy_bit */ UC251_CYCLE_ENTRY("mov_cy_bit", "MOV", "CY,DIRECT", 3, UC251_FIXED, 1, 1, 0),
  /* cycle-id: mov_bit51_cy */ UC251_CYCLE_ENTRY("mov_bit51_cy", "MOV", "DIRECT,CY", 2, UC251_FIXED, 1, 1, 0),
  /* cycle-id: mov_bit_cy */ UC251_CYCLE_ENTRY("mov_bit_cy", "MOV", "DIRECT,CY", 3, UC251_FIXED, 1, 1, 0),
  /* cycle-id: acall_addr11 */ UC251_CYCLE_ENTRY("acall_addr11", "ACALL", "DIRECT", 2, UC251_FIXED, 3, 3, 0),
  /* cycle-id: ecall_at_dr */ UC251_CYCLE_ENTRY("ecall_at_dr", "ECALL", "@DR", 2, UC251_FIXED, 3, 3, 0),
  /* cycle-id: ecall_addr24 */ UC251_CYCLE_ENTRY("ecall_addr24", "ECALL", "DIRECT", 4, UC251_FIXED, 3, 3, 0),
  /* cycle-id: lcall_at_wr */ UC251_CYCLE_ENTRY("lcall_at_wr", "LCALL", "@WR", 2, UC251_FIXED, 3, 3, 0),
  /* cycle-id: lcall_addr16 */ UC251_CYCLE_ENTRY("lcall_addr16", "LCALL", "DIRECT", 3, UC251_FIXED, 3, 3, 0),
  /* cycle-id: ret */ UC251_CYCLE_ENTRY("ret", "RET", "-", 1, UC251_FIXED, 3, 3, 0),
  /* cycle-id: eret */ UC251_CYCLE_ENTRY("eret", "ERET", "-", 1, UC251_FIXED, 3, 3, 0),
  /* cycle-id: reti */ UC251_CYCLE_ENTRY("reti", "RETI", "-", 1, UC251_FIXED, 3, 3, 0),
  /* cycle-id: ajmp_addr11 */ UC251_CYCLE_ENTRY("ajmp_addr11", "AJMP", "DIRECT", 2, UC251_FIXED, 3, 3, 0),
  /* cycle-id: ejmp_addr24 */ UC251_CYCLE_ENTRY("ejmp_addr24", "EJMP", "DIRECT", 4, UC251_FIXED, 3, 3, 0),
  /* cycle-id: ejmp_at_dr */ UC251_CYCLE_ENTRY("ejmp_at_dr", "EJMP", "@DR", 2, UC251_FIXED, 3, 3, 0),
  /* cycle-id: ljmp_at_wr */ UC251_CYCLE_ENTRY("ljmp_at_wr", "LJMP", "@WR", 2, UC251_FIXED, 3, 3, 0),
  /* cycle-id: ljmp_addr16 */ UC251_CYCLE_ENTRY("ljmp_addr16", "LJMP", "DIRECT", 3, UC251_FIXED, 3, 3, 0),
  /* cycle-id: sjmp_rel */ UC251_CYCLE_ENTRY("sjmp_rel", "SJMP", "DIRECT", 2, UC251_FIXED, 3, 3, 0),
  /* cycle-id: jmp_at_a_dptr */ UC251_CYCLE_ENTRY("jmp_at_a_dptr", "JMP", "@A+DPTR", 1, UC251_FIXED, 4, 4, 0),
  /* cycle-id: jc_rel */ UC251_CYCLE_ENTRY("jc_rel", "JC", "DIRECT", 2, UC251_CONDITIONAL, 1, 3, 0),
  /* cycle-id: jnc_rel */ UC251_CYCLE_ENTRY("jnc_rel", "JNC", "DIRECT", 2, UC251_CONDITIONAL, 1, 3, 0),
  /* cycle-id: jz_rel */ UC251_CYCLE_ENTRY("jz_rel", "JZ", "DIRECT", 2, UC251_CONDITIONAL, 1, 3, 0),
  /* cycle-id: jnz_rel */ UC251_CYCLE_ENTRY("jnz_rel", "JNZ", "DIRECT", 2, UC251_CONDITIONAL, 1, 3, 0),
  /* cycle-id: je_rel */ UC251_CYCLE_ENTRY("je_rel", "JE", "DIRECT", 2, UC251_CONDITIONAL, 1, 3, 0),
  /* cycle-id: jne_rel */ UC251_CYCLE_ENTRY("jne_rel", "JNE", "DIRECT", 2, UC251_CONDITIONAL, 1, 3, 0),
  /* cycle-id: jg_rel */ UC251_CYCLE_ENTRY("jg_rel", "JG", "DIRECT", 2, UC251_CONDITIONAL, 1, 3, 0),
  /* cycle-id: jle_rel */ UC251_CYCLE_ENTRY("jle_rel", "JLE", "DIRECT", 2, UC251_CONDITIONAL, 1, 3, 0),
  /* cycle-id: jsl_rel */ UC251_CYCLE_ENTRY("jsl_rel", "JSL", "DIRECT", 2, UC251_CONDITIONAL, 1, 3, 0),
  /* cycle-id: jsle_rel */ UC251_CYCLE_ENTRY("jsle_rel", "JSLE", "DIRECT", 2, UC251_CONDITIONAL, 1, 3, 0),
  /* cycle-id: jsg_rel */ UC251_CYCLE_ENTRY("jsg_rel", "JSG", "DIRECT", 2, UC251_CONDITIONAL, 1, 3, 0),
  /* cycle-id: jsge_rel */ UC251_CYCLE_ENTRY("jsge_rel", "JSGE", "DIRECT", 2, UC251_CONDITIONAL, 1, 3, 0),
  /* cycle-id: jbc_bit51_rel */ UC251_CYCLE_ENTRY("jbc_bit51_rel", "JBC", "DIRECT,DIRECT", 3, UC251_CONDITIONAL, 1, 3, 0),
  /* cycle-id: jbc_bit_rel */ UC251_CYCLE_ENTRY("jbc_bit_rel", "JBC", "DIRECT,DIRECT", 4, UC251_CONDITIONAL, 1, 3, 0),
  /* cycle-id: jb_bit51_rel */ UC251_CYCLE_ENTRY("jb_bit51_rel", "JB", "DIRECT,DIRECT", 3, UC251_CONDITIONAL, 1, 3, 0),
  /* cycle-id: jb_bit_rel */ UC251_CYCLE_ENTRY("jb_bit_rel", "JB", "DIRECT,DIRECT", 4, UC251_CONDITIONAL, 1, 3, 0),
  /* cycle-id: jnb_bit51_rel */ UC251_CYCLE_ENTRY("jnb_bit51_rel", "JNB", "DIRECT,DIRECT", 3, UC251_CONDITIONAL, 1, 3, 0),
  /* cycle-id: jnb_bit_rel */ UC251_CYCLE_ENTRY("jnb_bit_rel", "JNB", "DIRECT,DIRECT", 4, UC251_CONDITIONAL, 1, 3, 0),
  /* cycle-id: cjne_a_dir8_rel */ UC251_CYCLE_ENTRY("cjne_a_dir8_rel", "CJNE", "A,DIRECT,DIRECT", 3, UC251_CONDITIONAL, 2, 3, 0),
  /* cycle-id: cjne_a_imm8_rel */ UC251_CYCLE_ENTRY("cjne_a_imm8_rel", "CJNE", "A,IMM,DIRECT", 3, UC251_CONDITIONAL, 1, 3, 0),
  /* cycle-id: cjne_rn_imm8_rel */ UC251_CYCLE_ENTRY("cjne_rn_imm8_rel", "CJNE", "R,IMM,DIRECT", 4, UC251_CONDITIONAL, 3, 4, 0),
  /* cycle-id: cjne_at_ri_imm8_rel */ UC251_CYCLE_ENTRY("cjne_at_ri_imm8_rel", "CJNE", "@RI,IMM,DIRECT", 4, UC251_CONDITIONAL, 3, 4, 0),
  /* cycle-id: djnz_rn_rel */ UC251_CYCLE_ENTRY("djnz_rn_rel", "DJNZ", "R,DIRECT", 3, UC251_CONDITIONAL, 3, 4, 0),
  /* cycle-id: djnz_dir8_rel */ UC251_CYCLE_ENTRY("djnz_dir8_rel", "DJNZ", "DIRECT,DIRECT", 3, UC251_CONDITIONAL, 2, 3, 0),
  /* cycle-id: trap */ UC251_CYCLE_ENTRY("trap", "TRAP", "-", 1, UC251_FIXED, 1, 1, 0),
  /* cycle-id: nop */ UC251_CYCLE_ENTRY("nop", "NOP", "-", 1, UC251_FIXED, 1, 1, 0),
};

#undef UC251_CYCLE_ENTRY

static std::string
uc251_upper(const std::string &value)
{
  std::string result(value);
  for (std::string::size_type i= 0; i < result.size(); ++i)
    if (result[i] >= 'a' && result[i] <= 'z')
      result[i]= result[i] - 'a' + 'A';
  return result;
}

static bool
uc251_register_number(const std::string &token, const char *prefix, int *number)
{
  size_t n= strlen(prefix);
  if (token.compare(0, n, prefix) != 0 || token.size() == n)
    return false;
  char *end= NULL;
  long value= strtol(token.c_str() + n, &end, 10);
  if (!end || *end != '\0')
    return false;
  *number= (int)value;
  return true;
}

static std::string
uc251_operand_class(const std::string &raw, const char *mnemonic,
                    int length, t_mem opcode, t_mem sub)
{
  std::string token= uc251_upper(raw);
  while (!token.empty() && (token[token.size()-1] == ' ' || token[token.size()-1] == '\t'))
    token.erase(token.size()-1);
  while (!token.empty() && (token[0] == ' ' || token[0] == '\t'))
    token.erase(0, 1);

  if (token == "A" || token == "AB" || token == "DPTR" ||
      token == "@A+DPTR" || token == "@A+PC" || token == "@DPTR")
    return token;
  if (token == "C" || token == "CY")
    return "CY";
  if (!token.empty() && token[0] == '/')
    return "/BIT";

  int number= 0;
  if (uc251_register_number(token, "R", &number))
    {
      if (!strcmp(mnemonic, "MOV") && length == 3 &&
          (opcode == 0x7e || opcode == 0x7a) && ((sub & 0x0f) <= 1))
        return number <= 7 ? "RN" : "RM";
      return "R";
    }
  if (uc251_register_number(token, "WR", &number))
    return "WR";
  if (uc251_register_number(token, "DR", &number))
    return "DR";
  if (token.compare(0, 2, "@R") == 0 && token.compare(0, 3, "@WR") != 0)
    return "@RI";
  if (token.compare(0, 3, "@WR") == 0)
    return token.find('+') == std::string::npos ? "@WR" : "@WR+DIS";
  if (token.compare(0, 3, "@DR") == 0)
    return token.find('+') == std::string::npos ? "@DR" : "@DR+DIS";
  if (!token.empty() && token[0] == '#')
    {
      bool split_dr_immediate= !strcmp(mnemonic, "MOV") || !strcmp(mnemonic, "CMP") ||
        !strcmp(mnemonic, "ADD") || !strcmp(mnemonic, "SUB") ||
        !strcmp(mnemonic, "ANL") || !strcmp(mnemonic, "ORL") ||
        !strcmp(mnemonic, "XRL");
      if (split_dr_immediate && length == 4 && (sub & 0x0f) == 0x08)
        return "IMMZERO";
      if (split_dr_immediate && length == 4 && (sub & 0x0f) == 0x0c)
        return "IMMONE";
      return "IMM";
    }
  return "DIRECT";
}

static std::string
uc251_signature(const char *operand_text, const char *mnemonic,
                int length, t_mem opcode, t_mem sub)
{
  std::string input(operand_text ? operand_text : "");
  if (input.empty())
    return "-";
  std::string result;
  std::string token;
  for (std::string::size_type i= 0; i <= input.size(); ++i)
    {
      char c= i < input.size() ? input[i] : ',';
      if (c == ',')
        {
          if (!result.empty()) result+= ',';
          result+= uc251_operand_class(token, mnemonic, length, opcode, sub);
          token.clear();
        }
      else
        token+= c;
    }
  return result;
}

t_mem
cl_uc251::cycle_peek_r8(int n)
{
  n&= 0x1f;
  if (n == 11)
    return acc->get();
  if (n < 8)
    {
      int bank= (sfr->get(PSW) >> 3) & 3;
      return iram->get(bank * 8 + n);
    }
  return rfile[n - 8];
}

t_mem
cl_uc251::cycle_peek_dir8(t_mem addr)
{
  return addr < 0x80 ? iram->get(addr) : sfr->get(addr);
}

bool
cl_uc251::cycle_branch_taken(const char *id, t_addr addr)
{
  if (!strcmp(id, "jc_rel")) return bits->get(0xd7) != 0;
  if (!strcmp(id, "jnc_rel")) return bits->get(0xd7) == 0;
  if (!strcmp(id, "jz_rel")) return acc->get() == 0;
  if (!strcmp(id, "jnz_rel")) return acc->get() != 0;

  int z= (sfr->get(PSW1) & 0x02) != 0;
  int n= (sfr->get(PSW1) & 0x20) != 0;
  if (!strcmp(id, "je_rel")) return z;
  if (!strcmp(id, "jne_rel")) return !z;
  if (!strcmp(id, "jg_rel")) return !z && !bits->get(0xd7);
  if (!strcmp(id, "jle_rel")) return z || bits->get(0xd7);
  int nv= n ^ ((sfr->get(PSW) & bmOV) ? 1 : 0);
  if (!strcmp(id, "jsl_rel")) return nv;
  if (!strcmp(id, "jsle_rel")) return nv || z;
  if (!strcmp(id, "jsg_rel")) return !nv && !z;
  if (!strcmp(id, "jsge_rel")) return !nv;

  if (!strcmp(id, "jbc_bit51_rel") || !strcmp(id, "jb_bit51_rel") ||
      !strcmp(id, "jnb_bit51_rel"))
    {
      bool set= bits->get(rom->get(addr + 1)) != 0;
      return !strcmp(id, "jnb_bit51_rel") ? !set : set;
    }
  if (!strcmp(id, "jbc_bit_rel") || !strcmp(id, "jb_bit_rel") ||
      !strcmp(id, "jnb_bit_rel"))
    {
      t_mem sub= rom->get(addr + 1);
      t_mem byteaddr= rom->get(addr + 2);
      bool set= (cycle_peek_dir8(byteaddr) & (1 << (sub & 7))) != 0;
      return !strcmp(id, "jnb_bit_rel") ? !set : set;
    }
  if (!strcmp(id, "cjne_a_imm8_rel"))
    return acc->get() != rom->get(addr + 1);
  if (!strcmp(id, "cjne_a_dir8_rel"))
    return acc->get() != cycle_peek_dir8(rom->get(addr + 1));
  if (!strcmp(id, "cjne_rn_imm8_rel"))
    return cycle_peek_r8(rom->get(addr + 1) & 7) != rom->get(addr + 2);
  if (!strcmp(id, "cjne_at_ri_imm8_rel"))
    return iram->get(cycle_peek_r8(rom->get(addr + 1) & 1)) != rom->get(addr + 2);
  if (!strcmp(id, "djnz_rn_rel"))
    return ((cycle_peek_r8(rom->get(addr + 1) & 7) - 1) & 0xff) != 0;
  if (!strcmp(id, "djnz_dir8_rel"))
    return ((cycle_peek_dir8(rom->get(addr + 1)) - 1) & 0xff) != 0;

  return false;
}

int
cl_uc251::cycle_before_instruction(t_addr addr)
{
  if (cycle_profile_state == 0)
    return resGO;
  if (cycle_profile_state < 0)
    {
      const char *profile= getenv("UC251_CYCLE_PROFILE");
      fprintf(stderr, "STC32 cycle model: unsupported profile '%s' at PC=0x%06x\n",
              profile ? profile : "", (unsigned)addr);
      return resINV_INST;
    }

  // A console `timer start` must not accidentally couple this counter back
  // to the inherited flat tick domain.
  stc32_sysclk->run= false;
  t_mem wtst= sfr->get(0xe9) & 0xff;
  t_mem ckcon_xdm= sfr->get(0xea) & 0x07;
  if (wtst != 0 || ckcon_xdm != 0)
    {
      fprintf(stderr,
              "STC32 cycle model: unsupported wait configuration for profile "
              "stc32g12k128-source-wait0-v1 at PC=0x%06x (WTST=0x%02x, "
              "CKCON[2:0]=0x%x)\n", (unsigned)addr, (unsigned)wtst,
              (unsigned)ckcon_xdm);
      return resINV_INST;
    }

  chars decoded;
  int length= disass_251(addr, &decoded);
  std::string text(decoded.c_str());
  std::string::size_type split= text.find_first_of(" \t");
  std::string mnemonic= uc251_upper(text.substr(0, split));
  std::string operands;
  if (split != std::string::npos)
    {
      std::string::size_type first= text.find_first_not_of(" \t", split);
      if (first != std::string::npos) operands= text.substr(first);
    }
  std::string signature= uc251_signature(operands.c_str(), mnemonic.c_str(),
                                         length, rom->get(addr), rom->get(addr + 1));

  const struct uc251_cycle_entry *found= NULL;
  for (unsigned i= 0; i < sizeof(uc251_cycle_table)/sizeof(uc251_cycle_table[0]); ++i)
    if (uc251_cycle_table[i].length == length &&
        mnemonic == uc251_cycle_table[i].mnemonic &&
        signature == uc251_cycle_table[i].signature)
      {
        if (found)
          {
            fprintf(stderr, "STC32 cycle model: ambiguous form at PC=0x%06x (%s)\n",
                    (unsigned)addr, decoded.c_str());
            return resINV_INST;
          }
        found= &uc251_cycle_table[i];
      }

  if (!found)
    {
      fprintf(stderr,
              "STC32 cycle model: unknown form for profile stc32g12k128-source-wait0-v1 "
              "at PC=0x%06x (%s)\n", (unsigned)addr, decoded.c_str());
      return resINV_INST;
    }

  int clocks= found->value0;
  if (found->mode == UC251_CONDITIONAL && cycle_branch_taken(found->id, addr))
    clocks= found->value1;
  else if (found->mode == UC251_DIR8 && rom->get(addr + found->dir8_offset) >= 0x80)
    clocks= found->value1;
  stc32_sysclk->tick(clocks, clocks * get_xtal_tick());
  return resGO;
}
