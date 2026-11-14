---
name: hw-verify
description: "Use for hardware, firmware, RTOS or FPGA work. Simulate first, give a precise hardware check, never claim hardware results."
---
1. Isolate hardware behind interfaces. Unit-test pure logic on the host.
2. RTL: write a testbench first (simulator and cocotb or Verilator or iverilog as chosen in docs/DECISIONS.md). Show waveforms or assertions as evidence.
3. Keep docs/HW-CHECKLIST.md: board and revision, toolchain versions, pin map, clocks, voltages, expected measurements (scope, logic analyzer, UART log) with pass criteria.
4. Before any hardware action call out power, voltage, current and ESD risks.
5. Put exact build, flash and simulate commands in AGENTS.md Commands.
6. Never say flashed, boots, timing met or pin works unless the human confirms it. Write "simulated only" or "needs hardware check".

Feedback: if this skill or agent misled you or fell short, add one line to docs/skill-feedback.md (name | problem | fix idea). Do not edit skills or agents mid-task; skill-evolve applies the fixes at handoff (hackathon: at each wave end, by the integration owner).
