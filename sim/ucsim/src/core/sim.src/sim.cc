/*
 * Simulator of microcontrollers (sim.cc)
 *
 * Copyright (C) 1999 Drotos Daniel
 * 
 * To contact author send email to dr.dkdb@gmail.com
 *
 */

/* This file is part of microcontroller simulator: ucsim.

UCSIM is free software; you can redistribute it and/or modify
it under the terms of the GNU General Public License as published by
the Free Software Foundation; either version 2 of the License, or
(at your option) any later version.

UCSIM is distributed in the hope that it will be useful,
but WITHOUT ANY WARRANTY; without even the implied warranty of
MERCHANTABILITY or FITNESS FOR A PARTICULAR PURPOSE.  See the
GNU General Public License for more details.

You should have received a copy of the GNU General Public License
along with UCSIM; see the file COPYING.  If not, write to the Free
Software Foundation, 59 Temple Place - Suite 330, Boston, MA
02111-1307, USA. */
/*@1@*/

//#include "ddconfig.h"

#define _WITH_DPRINTF
#include <stdio.h>
#include <stdlib.h>
//#include <unistd.h>
#include <string.h>
//#include "i_string.h"

// prj
#include "globals.h"
#include "utils.h"

// cmd
#include "cmd_execcl.h"

// local, sim.src
//#include "simcl.h"
//#include "appcl.h"
#include "simifcl.h"


/*
 * Simulator
 */

cl_sim::cl_sim(class cl_app *the_app):
  cl_base()
{
  app= the_app;
  uc= 0;
  state= SIM_NONE;
  //arguments= new cl_list(2, 2);
  //accept_args= more_args?strdup(more_args):0;
  gui= new cl_gui(this);
}

int
cl_sim::init(void)
{
  cl_base::init();
  exec_limit= 0;
  build_cmdset(app->get_commander()->cmdset);
  if (!(uc= mk_controller()))
    return(1);
  uc->init();
  uc->reset();
  simif= uc->get_hw("simif", 0);
  return(0);
}

cl_sim::~cl_sim(void)
{
  if (uc)
    delete uc;
}

struct cpu_entry *
cl_sim::type_entry(chars type_str)
{
  const char *typ= 0;
  if (cpus == NULL)
    return NULL;
  if (type_str.empty())
    {
      class cl_optref type_option(this);
      type_option.init();
      type_option.use("cpu_type");
      if ((typ= type_option.get_value(typ)) == 0)
	typ= cpus[0].type_str;
      type_str= typ;
    }
  if (type_str.empty())
    return NULL;
  int i= 0;
  while ((cpus[i].type_str != NULL) &&
	 !type_str.iequal(cpus[i].type_str))
    i++;
  if (cpus[i].type_str == NULL)
    return(NULL);
  return &cpus[i];
}

class cl_uc *
cl_sim::mk_controller(void)
{
  return(new cl_uc(this));
}


int
cl_sim::step(void)
{
  int res;
  //if (state & SIM_GO)
    {
      if (steps_done == 0)
	start_at= dnow();

      res= uc->do_inst(); 

      //if (res < resSTOP)
	steps_done++;
	//else
	{
	  if (res >= resSTOP)
	    stop(res);
	}
      
      if ((steps_todo > 0) &&
	  (steps_done >= steps_todo))
	stop(resSTEP);
      
      if (uc->stop_at_time &&
	  uc->stop_at_time->reached())
	{
	  delete uc->stop_at_time;
	  uc->stop_at_time= NULL;
	  stop(resBREAKPOINT);
	}
    }
  return(0);
}

void
cl_sim::set_limit(u32_t new_limit)
{
  exec_limit= new_limit;
  if (exec_limit)
    {
      // restart instr counting
      steps_todo= exec_limit;
      steps_done= 0;
    }
}


/*int
cl_sim::do_cmd(char *cmdstr, class cl_console *console)
{
  class cl_cmdline *cmdline;
  class cl_cmd *cm;
  int retval= 0;

  cmdline= new cl_cmdline(cmdstr, console);
  cmdline->init();
  cm= cmd->cmdset->get_cmd(cmdline);
  if (cm)
    retval= cm->work(cmdline, console);
  delete cmdline;
  if (cm)
    return(retval);
  return(console->interpret(cmdstr));
}*/

void
cl_sim::start(class cl_console_base *con, unsigned long steps_to_do)
{
  class cl_commander_base *cmd= app->get_commander();
  state|= SIM_GO;
  if (con)
    {
      con->set_flag(CONS_FROZEN, true);
      cmd->freeze(con);
      cmd->update_active();
    }
  if (uc)
    start_tick= uc->ticks->get_ticks();
  steps_done= 0;
  steps_todo= steps_to_do;
  if ((steps_todo == 0) && (uc->stop_at_time == NULL))
    steps_todo= exec_limit;
}

void
cl_sim::emulation(class cl_console_base *con)
{
  class cl_commander_base *cmd= app->get_commander();
  if (uc)
    {
      state|= SIM_STARTEMU;
      if (con)
	{
	  con->set_flag(CONS_FROZEN, true);
	  cmd->freeze(con);
	  cmd->update_active();
	}
      start_tick= uc->ticks->get_ticks();
    }
}

void
cl_sim::stop(int reason)
{
  class cl_commander_base *cmd= app->get_commander();
  class cl_option *o= app->options->get_option("quit");
  unsigned long dt= uc?(uc->ticks->get_ticks() - start_tick):0;
  class cl_console_base *con= NULL;

  if (cmd!=NULL)
    con= cmd->frozen_or_actual();

  state&= ~(SIM_GO|SIM_EMU);
  stop_at= dnow();
  if (simif)
    simif->cfg_set(simif_reason, reason);

  /* RGDB clients consume stop replies as RSP packets.  Keep that transport
     separate from the human command-console transcript below. */
  class cl_rgdb *rgdb= NULL;
  if (con)
    rgdb= dynamic_cast<class cl_rgdb *>(con);
  if (rgdb && cmd->frozen())
    {
      if (reason == resBREAKPOINT)
	{
	  class cl_brk *b= uc->fbrk_at(uc->PC);
	  if (b)
	    {
	      b->breaking();
	      steps_done= 0;
	    }
	}
      if (con == cmd->frozen())
	con->set_flag(CONS_FROZEN, false);
      rgdb->notify_stop(reason);
      cmd->freeze(0);
      cmd->update_active();
      return;
    }

  class cl_brk *b= NULL;
  if (reason == resBREAKPOINT)
    {
      b= uc->fbrk_at(uc->PC);
    }
  if (b)
    {
      class cl_option *o;
      o= app->options->get_option("beep_break");
      bool e= false;
      if (o) o->get_value(&e);
      if (e)
	if (con) con->dd_printf("\007");

      b->breaking();
      steps_done= 0;
    }
  
  if (!(state & SIM_GO) &&
      cmd->frozen())
    {
      fflush(stdout); // Needed to make sure we get the right simulator output order
      
      if (reason == resUSER &&
	  cmd->frozen() && cmd->frozen()->input_avail())
	cmd->frozen()->read_line();
      if (con) con->un_redirect();
      if (con) con->dd_color("debug");
      // Stop message should start with a newline, to avoid mixing this line with previous output from simulated program
      if (con) con->dd_printf("\nStop at 0x%06x: (%d) ", AU(uc->PC), reason);
      switch (reason)
	{
	case resHALT:
	  if (con) con->dd_printf("Halted\n");
	  break;
	case resINV_ADDR:
	  if (con) con->dd_printf("Invalid address\n");
	  break;
	case resSTACK_OV:
	  if (con) con->dd_printf("Stack overflow\n");
	  break;
	case resBREAKPOINT:
	  if (con) {
	    con->dd_printf("Breakpoint\n");
	    uc->print_regs(cmd->frozen());
	  }
	  steps_done= 0;
	  break;
	case resEVENTBREAK:
	  if (con) {
	    con->dd_printf("Event break\n");
	    uc->print_regs(con);
	  }
	  steps_done= 0;
	  break;
	case resINTERRUPT:
	  if (con) con->dd_printf("Interrupt\n");
	  break;
	case resWDTRESET:
	  if (con) con->dd_printf("Watchdog reset\n");
	  break;
	case resUSER:
	  if (con) con->dd_printf("User stopped\n");
	  break;
	case resINV_INST:
	  {
	    if (con) con->dd_printf("Invalid instruction");
	    if (uc->rom)
	      if (con) con->dd_printf(" 0x%04x\n",
				      MU32(uc->rom->get(uc->instPC)));
	  }
         break;
	case resSTEP:
	  if (con) {
	    con->dd_printf("stepped %ld ticks\n", dt);
	    uc->print_regs(con);
	  }
	  break;
	case resERROR:
	  // uc::check_error prints error messages...
	  break;
	case resSIMIF:
	  if (con) con->dd_printf("Program stopped itself\n");
	  break;
	case resSELFJUMP:
	  if (con) con->dd_printf("Jump to itself\n");
	  break;
        case resNOT_DONE:
          if (con) con->dd_printf("Instruction is still executing\n");
          break;
	default:
	  if (con) con->dd_printf("Unknown reason\n");
	  break;
	}
      if (con) con->dd_cprintf("answer", "F 0x%06x\n", AU(uc->PC)); // for sdcdb
      if ((reason != resSTEP) ||
	  (steps_done > 1))
	{
	  if (!application->quiet)
	    {
	      if (con) {
		con->dd_printf("Simulated %lu ticks (%.3e sec)\n",
			       dt,
			       dt*(1/uc->get_xtal()));
		con->dd_printf("Host usage: %f sec, rate=%f\n",
			       stop_at - start_at,
			       (dt*(1/uc->get_xtal())) / (stop_at - start_at));
	      }
	    }
	}
      if ((reason == resBREAKPOINT) ||
	  (reason == resEVENTBREAK))
	uc->displays->do_display(NULL);	  
      if (con == cmd->frozen()) {
	con->set_flag(CONS_FROZEN, false);
	con->print_prompt();
      }
      cmd->freeze(0);
    }

  bool q_opt= false;
  if (o)
    o->get_value(&q_opt);
  if (!(state & SIM_GO) &&
      q_opt)
    state|= SIM_QUIT;
  
  cmd->update_active();
}

void
cl_sim::change_run(int reason)
{
  if (state & SIM_GO)
    stop(reason);
  else
    start(0, 0);
}

/*
 */

void
cl_sim::build_cmdset(class cl_cmdset *cmdset)
{
  class cl_cmd *cmd;

  cmdset->add(cmd= new cl_run_cmd("run", 0));
  cmd->init();
  cmd->add_name("go");
  cmd->add_name("r");
  cmd->add_name("continue");
  
  cmdset->add(cmd= new cl_stop_cmd("stop", 0));
  cmd->init();

  cmdset->add(cmd= new cl_step_cmd("step", true));
  cmd->init();
  cmd->add_name("s");

  cmdset->add(cmd= new cl_next_cmd("next", true));
  cmd->init();
  cmd->add_name("n");

  cmdset->add(cmd= new cl_emu_cmd("emulation", 0));
  cmd->init();

  //class cl_super_cmd *super_cmd;
  //class cl_cmdset *cset;
  /*
    {
    // info
    super_cmd= (class cl_super_cmd *)(cmdset->get_cmd("info"));
    if (super_cmd)
      cset= super_cmd->get_subcommands();
    else {
      cset= new cl_cmdset();
      cset->init();
    }
    if (!super_cmd) {
    cmdset->add(cmd= new cl_super_cmd("info", 0, cset));
    cmd->init();
    set_info_help(cmd);
    }
    }
  */
}


/*
 * Messages to broadcast
 */
/*
void
cl_sim::mem_cell_changed(class cl_address_space *mem, t_addr addr)
{
  if (uc)
    uc->mem_cell_changed(mem, addr);
  else
    printf("JAJ sim\n");
}
*/

/*
 * GDB server
 ********************************************************************
 */

cl_rgdb_listener::cl_rgdb_listener(int serverport, class cl_app *the_app, cl_sim *asim):
  cl_listen_console(serverport, the_app)
{
  sim= asim;
}

class cl_console_base *
cl_rgdb_listener::mk_console(cl_f *fi, cl_f *fo)
{
  class cl_console_base *c;
  /* The listener is created before main() attaches the simulator. */
  sim= app->get_sim();
  c= new cl_rgdb(fi, fo, app, sim);
  return c;
}


cl_rgdb::cl_rgdb(cl_f *fi, cl_f *fo, class cl_app *the_app, class cl_sim *asim):
  cl_console(fi, fo, the_app)
{
  sim= asim;
}

cl_rgdb::~cl_rgdb(void)
{
  cleanup_fetch_breakpoints();
}

int
cl_rgdb::init(void)
{
  cl_base::init();
  prev_quit= -1;
  set_interactive(false);
  set_flag(CONS_NOWELCOME, true);
  set_cooked(false);
  set_flag(CONS_ECHO, false);
  thread_id_reported= false;
  fin->echo(NULL);
  ack= true;
  waiting_for_stop= false;
  last_reply= 0;
  return 0;
}

bool
cl_rgdb::input_active(void) const
{
  /* A running target freezes its controlling console.  RSP still needs to
     observe socket EOF (and future asynchronous requests) while it waits for
     the target to stop. */
  return waiting_for_stop || cl_console::input_active();
}

static int
rgdb_hex_value(char c)
{
  if (c >= '0' && c <= '9')
    return c - '0';
  if (c >= 'a' && c <= 'f')
    return c - 'a' + 10;
  if (c >= 'A' && c <= 'F')
    return c - 'A' + 10;
  return -1;
}

static const int rgdb_packet_size= 0x4000;
/* Keep target XML replies bounded and let the client request subsequent chunks. */
static const int rgdb_xfer_chunk_size= 0x300;

int
cl_rgdb::register_bytes(int nr) const
{
  if (!sim || !sim->uc)
    return 0;
  int bits= sim->uc->gdb_register_bitsize(nr);
  return (bits > 0 && !(bits & 7)) ? bits / 8 : 0;
}

bool
cl_rgdb::parse_register(const char *hex, int bytes, t_mem *value) const
{
  t_mem v= 0;
  int i;

  if (!hex || !value || bytes <= 0 || bytes > (int)sizeof(t_mem))
    return false;
  for (i= 0; i < bytes * 2; i++)
    {
      int nibble= rgdb_hex_value(hex[i]);
      if (nibble < 0)
        return false;
      v= (v << 4) | (t_mem)nibble;
    }
  *value= v;
  return true;
}

void
cl_rgdb::append_register(chars *out, t_mem value, int bytes) const
{
  int i;

  for (i= bytes - 1; i >= 0; i--)
    out->appendf("%02x", (unsigned int)((value >> (i * 8)) & 0xff));
}

bool
cl_rgdb::parse_address_length(const char *spec,
                              t_addr *addr, unsigned long *length) const
{
  char *end= NULL;
  unsigned long a, n;

  if (!spec || !*spec)
    return false;
  a= strtoul(spec, &end, 16);
  if (end == spec || *end != ',')
    return false;
  char *length_start= end + 1;
  n= strtoul(length_start, &end, 16);
  if (end == length_start || *end != '\0')
    return false;
  if (!sim || !sim->uc || a > sim->uc->PCmask)
    return false;
  *addr= (t_addr)a;
  *length= n;
  return true;
}

bool
cl_rgdb::add_fetch_breakpoint(t_addr addr)
{
  class cl_fetch_brk *b;

  if (!sim || !sim->uc || !sim->uc->rom ||
      !sim->uc->rom->valid_address(addr))
    return false;
  if (sim->uc->fbrk_at(addr))
    return true;
  b= new cl_fetch_brk(sim->uc->rom, sim->uc->make_new_brknr(),
                      addr, brkFIX, 0);
  b->init();
  sim->uc->fbrk->add_bp(b);
  owned_fetch_breakpoints.add(b);
  return true;
}

bool
cl_rgdb::remove_fetch_breakpoint(t_addr addr)
{
  if (!sim || !sim->uc || !sim->uc->rom ||
      !sim->uc->rom->valid_address(addr))
    return false;
  class cl_brk *b= sim->uc->fbrk_at(addr);
  if (b && owned_fetch_breakpoints.index_of(b, NULL))
    {
      owned_fetch_breakpoints.disconn(b);
      sim->uc->fbrk->del_bp(addr);
    }
  return true;
}

void
cl_rgdb::cleanup_fetch_breakpoints(void)
{
  while (owned_fetch_breakpoints.count)
    {
      class cl_brk *b=
	(class cl_brk *)owned_fetch_breakpoints.at(0);
      owned_fetch_breakpoints.disconn_at(0);
      /* cl_app destroys the simulator before its consoles.  Only touch the
         collection while this console still points at the active simulator. */
      if (app && app->get_sim() == sim && sim && sim->uc && sim->uc->fbrk)
	{
	  bool active= false;
	  for (int i= 0; i < sim->uc->fbrk->count; i++)
	    if (sim->uc->fbrk->at(i) == b)
	      {
		active= true;
		break;
	      }
	  if (active)
	    sim->uc->fbrk->del_bp(b->addr);
	}
    }
}

void
cl_rgdb::release_frozen_console(void)
{
  class cl_commander_base *cmd= app ? app->get_commander() : NULL;

  waiting_for_stop= false;
  if (cmd && cmd->frozen() == this)
    {
      set_flag(CONS_FROZEN, false);
      cmd->freeze(0);
      cmd->update_active();
    }
}

int
cl_rgdb::read_line(void)
{
  int i, b[2]= { 0, 0 };

  do {
    i= fin->read(b, 1);
    if (i < -1)
      {
	return -1;
      }
    else if (i < 0)
      {
	/* cl_f reports a temporarily empty input buffer as -1.  Keep any
	   partial RSP packet for the next input event. */
	return 0;
      }
    else if (i == 0)
      {
	return fin->eof() ? -1 : 0;
      }
    else if (i > 0)
      {
	if (lbuf.empty())
	  {
	    if (b[0] == '$')
	      lbuf+= (char)(b[0]);
	    else if (b[0] == '+')
	      {
		return 0;
	      }
	    else if (b[0] == '-')
	      {
		if (ack && last_reply.nempty())
		  send(last_reply.c_str());
		return 0;
	      }
	    else if (b[0] == 3)
	      {
		/* RSP interrupt is a raw 0x03 byte, not a framed packet.  Only the
		   console that started the current run may stop it; an idle byte is
		   ignored so it cannot manufacture an unsolicited stop reply. */
		if (waiting_for_stop && sim && (sim->state & SIM_GO))
		  sim->stop(resUSER);
		return 0;
	      }
	  }
	else
	  {
	    lbuf+= (char)(b[0]);
	    int p= lbuf.pos('#');
	    /* qSupported advertises the maximum payload size.  A partial frame
	       must obey the same bound so a client cannot grow lbuf forever. */
	    if ((p < 0 && lbuf.len() > rgdb_packet_size + 1) ||
		(p >= 0 && p - 1 > rgdb_packet_size))
	      {
		if (ack)
		  send("-");
		lbuf= 0;
		return 0;
	      }
	    if (p >= 0)
	      {
		if (lbuf.len() > p+2)
		  {
		    int high= rgdb_hex_value(lbuf.c(p+1));
		    int low= rgdb_hex_value(lbuf.c(p+2));
		    int expected= (high < 0 || low < 0) ? -1 :
		      (high << 4) | low;
		    int actual= 0;
		    int j;
		    for (j= 1; j < p; j++)
		      actual= (actual + (unsigned char)lbuf.c(j)) & 0xff;
		    if (expected < 0 || actual != expected)
		      {
			if (ack)
			  send("-");
			lbuf= 0;
			return 0;
		      }
		    return 1;
		  }
	      }
	  }
      }
  }
  while (i > 0);
  return 0;
}

int
cl_rgdb::proc_input(class cl_cmdset *cmdset)
{
  int i= read_line();
  if (i < 0)
    {
      /* An unexpected disconnect is fail-closed: stop the target before the
         console is deleted, then release the frozen owner.  The destructor
         removes this session's fetch breakpoints. */
      if (waiting_for_stop && sim && (sim->state & SIM_GO))
	sim->stop(resUSER);
      release_frozen_console();
      return 1;
    }
  if (i == 0)
    {
      return 0;
    }
  if (ack)
    {
      send("+");
    }
  int hash= lbuf.pos('#');
  chars payload= lbuf.substr(1, hash - 1);
  int result= proc_command(payload);
  lbuf= 0;
  return result;
}

int
cl_rgdb::proc_command(chars payload)
{
  const char *p= payload.c_str();

  if (!p || !*p)
    {
      reply("");
      return 0;
    }
  switch (*p)
    {
    case 'q': case 'Q': procq(payload); break;
    case 'H': reply("OK"); break;
    case '?': reply("S05"); break;
    case 'g': procg(); break;
    case 'G':
      {
	const char *hex= p + 1;
	int count= sim->uc->gdb_register_count();
	int expected= 0;
	int nr;
	for (nr= 0; nr < count; nr++)
	  expected+= register_bytes(nr) * 2;
	if ((int)strlen(hex) != expected)
	  {
	    reply("E01");
	    break;
	  }
	t_mem *values= new t_mem[count];
	int offset= 0;
	bool valid= true;
	for (nr= 0; nr < count && valid; nr++)
	  {
	    int bytes= register_bytes(nr);
	    valid= parse_register(hex + offset, bytes, &values[nr]) &&
	      sim->uc->gdb_validate_register(nr, values[nr]);
	    offset+= bytes * 2;
	  }
	if (valid)
	  valid= sim->uc->gdb_validate_registers(values, count);
	if (valid)
	  valid= sim->uc->gdb_write_registers(values, count);
	delete [] values;
	reply(valid ? "OK" : "E01");
	break;
      }
    case 'p':
      {
	char *end= NULL;
	unsigned long nr= strtoul(p + 1, &end, 16);
	if (end == p + 1 || *end != '\0' ||
	    nr >= (unsigned long)sim->uc->gdb_register_count())
	  reply("E01");
	else
	  {
	    t_mem value;
	    int bytes= register_bytes((int)nr);
	    chars r;
	    if (bytes && sim->uc->gdb_read_register((int)nr, &value))
	      {
	        append_register(&r, value, bytes);
	        reply(r);
	      }
	    else
	      reply("E01");
	  }
	break;
      }
    case 'P':
      {
	char *end= NULL;
	unsigned long nr= strtoul(p + 1, &end, 16);
	if (end == p + 1 || *end != '=')
	  {
	    reply("E01");
	    break;
	  }
	if (nr >= (unsigned long)sim->uc->gdb_register_count())
	  {
	    reply("E01");
	    break;
	  }
	int bytes= register_bytes((int)nr);
	t_mem value;
	if (!bytes || (int)strlen(end + 1) != bytes * 2 ||
	    !parse_register(end + 1, bytes, &value) ||
	    !sim->uc->gdb_validate_register((int)nr, value) ||
	    !sim->uc->gdb_write_register((int)nr, value))
	  reply("E01");
	else
	  reply("OK");
	break;
      }
    case 'c': case 's':
      {
	char *end= NULL;
	if (sim->state & SIM_GO)
	  {
	    reply("E01");
	    break;
	  }
	if (*(p + 1))
	  {
	    unsigned long value= strtoul(p + 1, &end, 16);
	    if (end == p + 1 || *end != '\0' || value > sim->uc->PCmask)
	      {
		reply("E01");
		break;
	      }
	    sim->uc->set_PC((t_addr)value);
	  }
	waiting_for_stop= true;
	sim->start(this, (*p == 's') ? 1 : 0);
	return 0;
      }
    case 'Z': case 'z':
      {
	t_addr addr;
	unsigned long length;
	if (p[1] != '0' || p[2] != ',' ||
	    !parse_address_length(p + 3, &addr, &length) || length != 1)
	  reply("E01");
	else if (*p == 'Z')
	  reply(add_fetch_breakpoint(addr) ? "OK" : "E01");
	else
	  reply(remove_fetch_breakpoint(addr) ? "OK" : "E01");
	break;
      }
    case 'm':
      {
	t_addr addr;
	unsigned long length;
	if (!parse_address_length(p + 1, &addr, &length) ||
	    length > 0x1000 || !sim->uc->rom ||
	    (length && !sim->uc->rom->valid_address(addr + length - 1)))
	  {
	    reply("E01");
	    break;
	  }
	chars r;
	for (unsigned long j= 0; j < length; j++)
	  r.appendf("%02x", (unsigned int)(sim->uc->rom->read(addr + j) & 0xff));
	reply(r);
	break;
      }
    case 'M': case 'X':
      reply("E01");
      break;
    case 'v':
      if (strcmp(p, "vCont?") == 0)
	reply("vCont;c;s");
      else if (strcmp(p, "vCont;c") == 0)
	proc_command(chars("c"));
      else if (strcmp(p, "vCont;s") == 0)
	proc_command(chars("s"));
      else
	reply("");
      break;
    case 'D':
      cleanup_fetch_breakpoints();
      reply("OK");
      {
	bool was_running= sim && (sim->state & SIM_GO);
	release_frozen_console();
	if (sim && !was_running)
	  sim->start(NULL, 0);
      }
      return 1;
    default:
      reply("");
      break;
    }
  return 0;
}


int
cl_rgdb::procq(chars l)
{
  chars q= l.substr(1, l.len() - 1);

  if (q == "fThreadInfo")
    {
	if (!thread_id_reported)
	  {
	    thread_id_reported= true;
	    return reply("m1");
	  }
	return reply("l");
    }
  else if (q == "sThreadInfo") reply("l");
  else if (q == "C") reply("qC1");
  else if (q == "Attached") reply("1");
  else if (q.starts_with("Supported"))
	{
	  chars supported;
	  supported.format("PacketSize=%x;QStartNoAckMode+;"
			   "qXfer:features:read+;swbreak+", rgdb_packet_size);
	  if (sim->uc->gdb_supports_frame_pc())
	    supported.append(";qFramePc+;qFramePcEnd+;qStackByte+");
	  reply(supported);
	}
  else if (q.starts_with("FramePc:"))
	{
	  const char *spec= q.c_str() + strlen("FramePc:");
	  unsigned long offset= 0;
	  int length= strlen(spec);
	  bool valid= length > 0 && length <= 4;
	  for (int i= 0; valid && i < length; i++)
	    {
	      int nibble= rgdb_hex_value(spec[i]);
	      if (nibble < 0)
		valid= false;
	      else
		offset= (offset << 4) | nibble;
	    }
	  t_mem pc;
	  enum gdb_frame_pc_status status= GDB_FRAME_PC_ERROR;
	  if (valid)
	    status= sim->uc->gdb_read_frame_pc((t_addr)offset, &pc);
	  if (status == GDB_FRAME_PC_VALUE)
	    {
	      chars result;
	      result.format("%06x", (unsigned int)pc);
	      reply(result);
	    }
	  else if (status == GDB_FRAME_PC_END)
	    /* qFramePcEnd+ defines E02 as the expected SPX stack boundary. */
	    reply("E02");
	  else
	    reply("E01");
	}
  else if (q.starts_with("StackByte:"))
	{
	  const char *spec= q.c_str() + strlen("StackByte:");
	  unsigned long offset= 0;
	  int length= strlen(spec);
	  bool valid= length > 0 && length <= 4;
	  for (int i= 0; valid && i < length; i++)
	    {
	      int nibble= rgdb_hex_value(spec[i]);
	      if (nibble < 0)
		valid= false;
	      else
		offset= (offset << 4) | nibble;
	    }
	  t_mem value;
	  if (valid && sim->uc->gdb_read_stack_byte((t_addr)offset, &value))
	    {
	      chars result;
	      result.format("%02x", (unsigned int)(value & 0xff));
	      reply(result);
	    }
	  else
	    reply("E01");
	}
  else if (q == "TStatus") reply("");
  else if (q == "Offsets") reply("Text=0;Data=0;Bss=0");
  else if (q == "StartNoAckMode")
    {
      ack= false;
      reply("OK");
    }
  else if (q.starts_with("Xfer:features:read:target.xml:"))
    {
	const char *spec= q.c_str() + strlen("Xfer:features:read:target.xml:");
	char *end= NULL;
	unsigned long offset= strtoul(spec, &end, 16);
	unsigned long length;
	chars xml;
	if (end == spec || *end != ',')
	  return reply("E01");
	char *length_start= end + 1;
	length= strtoul(length_start, &end, 16);
	if (end == length_start || *end != '\0' || length == 0)
	  return reply("E01");
	if (length > (unsigned long)rgdb_xfer_chunk_size)
	  length= rgdb_xfer_chunk_size;
	xml.format("<?xml version=\"1.0\"?>"
	           "<!DOCTYPE target SYSTEM \"gdb-target.dtd\">"
	           "<target>"
	           "<architecture>%s</architecture>"
	           "<feature name=\"%s\">",
	           sim->uc->gdb_architecture(), sim->uc->gdb_feature_name());
	for (int nr= 0; nr < sim->uc->gdb_register_count(); nr++)
	  xml.appendf("<reg name=\"%s\" bitsize=\"%d\" type=\"%s\" regnum=\"%d\"/>",
	              sim->uc->gdb_register_name(nr),
	              sim->uc->gdb_register_bitsize(nr),
	              sim->uc->gdb_register_type(nr), nr);
	xml.append("</feature></target>");
	if (offset >= (unsigned long)xml.len())
	  return reply("l");
	if (length > (unsigned long)xml.len() - offset)
	  length= xml.len() - offset;
	chars chunk= xml.substr(offset, length);
	chars result;
	result.append((offset + length < (unsigned long)xml.len()) ? 'm' : 'l');
	result.append(chunk.c_str());
	reply(result);
    }
  else
    reply("");

  return 0;
}


/* Report register values */

int
cl_rgdb::procg(void)
{
  chars r;
  for (int nr= 0; nr < sim->uc->gdb_register_count(); nr++)
    {
      t_mem value;
      int bytes= register_bytes(nr);
      if (!bytes || !sim->uc->gdb_read_register(nr, &value))
        return reply("E01");
      append_register(&r, value, bytes);
    }
  reply(r);
  return 0;
}


int
cl_rgdb::reply(const char *s)
{
  u8_t sum= 0;
  int i;
  for (i= 0; s[i]; i++)
    sum+= s[i];
  chars m("$");
  char checksum[3];
  snprintf(checksum, sizeof(checksum), "%02x", (unsigned int)sum);
  m.append(s);
  m.append('#');
  m.append(checksum);
  last_reply= m;
  send(m.c_str());
  return 0;
}

void
cl_rgdb::send(const char *s)
{
  class cl_f *fo= get_fout();
  if (fo && s)
    fo->write(s, (int)strlen(s));
  fflush(NULL);
}

void
cl_rgdb::notify_stop(int reason)
{
  int signal= (reason == resUSER) ? 2 : 5;
  chars r;

  waiting_for_stop= false;
  r.format("T%02xpc:", signal);
  append_register(&r, sim->uc->PC,
                  register_bytes(sim->uc->gdb_pc_register()));
  r.append(';');
  reply(r);
}


/* End of sim.src/sim.cc */
