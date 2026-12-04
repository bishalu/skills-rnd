# Sandbox

Read when building a Shinka task's candidate sandbox or its containment tests ([setup.md](setup.md), `sandbox`).

- **The boundary** `boundary`. The candidate runs where it cannot reach files, network or labels: a fresh namespace,
  empty tmpfs over home and data drives, only the libraries it needs bound read-only, rlimits plus a cgroup memory
  cap. The trusted process holds the labels and computes every score from the candidate's returned data.
- **Test what was reached** `reached`. A containment test tries to cross the boundary and asserts what it reached. A
  test that only checks that one named door is refused passes while another door is open.
- **Score outside the candidate's process** `score-outside`. Shinka's `run_shinka_eval` imports the candidate into the
  evaluator's own process, so with the defaults the labels and the candidate share memory. Run the experiment in a
  child process that returns data only, and score in the parent.
- **A screen is a first layer** `screen`. In-process Python can't be sandboxed (audit hooks observe; they don't
  contain), so an AST screen of the EVOLVE region is a first layer only: forbid file, OS, frame and dynamic-attribute
  access, as AlphaEvolve's guide does. A literal-count lint skips docstrings and comments, or explanatory programs
  fail it.
- **Folds** `fold-jail`. When the candidate fits per fold, run each fold in a forked child that keeps only that fold's
  fit-half labels (rebind every name holding the rest before the candidate runs), and test it with a candidate that
  walks the stack (`gi_frame.f_back`) and counts the labels it reaches.
- **Raw numbers across every boundary, never a pickle** `no-pickle`. Unpickling runs code, so a pickle from the child
  escapes into the process that holds the labels.
- **Validate in trusted code** `trusted-validate`. Check the candidate's structure with the loader's own validator in
  a trusted child, on the data the sandbox returned. A list of errors built next to the candidate's code can be
  forged.
- **Jail limits against this wave's data** `jail-limits`. Size every limit (file size, memory, tmpfs, open files,
  time) from what the jail is given this wave, not last wave: data grows between waves, and a limit it outgrows fails
  at setup as an error that reads like infrastructure (`File too large`). Check each limit against the bytes copied
  in at setup and again at every new wave.
