-- Build time only. Follow imports using the exact Lean version being packaged.
import Lean.Environment
open Lean

def main (args : List String) : IO Unit := do
  let [entry] := args | throw <| IO.userError "expected the compiled Std.olean"
  initSearchPath (← findSysroot)
  let (root, _) ← readModuleData entry
  let env ← importModules root.imports {}
  for name in env.header.moduleNames do
    IO.println (← findOLean name)
