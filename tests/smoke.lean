import Std

theorem result (x : Rat) (h : x = 3/4) : 8 * x = 6 := by grind
#print axioms result

example (start finish : Int) (h : start ≥ 10) (d : finish ≥ start + 7)
    (limit : finish ≤ 16) : False := by omega

example (verified reviewed : Prop) (h : verified → reviewed)
    (missing : ¬ reviewed) : ¬ verified := by
  exact fun v => missing (h v)

example (m : Std.HashMap Nat Nat) (i j : Nat) (h : i ≠ j) :
    (m.insert i 42)[j]? = m[j]? := by simp [Std.HashMap.getElem?_insert, h]

example (need haveIDs : Std.HashSet Nat) (id : Nat) :
    id ∈ need \ haveIDs ↔ id ∈ need ∧ id ∉ haveIDs := by simp

example : (date("2024-02-28")).addDays 2 = date("2024-03-01") := by decide
