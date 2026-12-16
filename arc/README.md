# Running the TrOCR fine-tune on ARC (Virginia Tech)

Cluster **Falcon**, partition **`l40s_normal_q`** (NVIDIA L40S 48 GB). Everything below is checked
against ARC's docs as of Dec 2026; module names can change, so the scripts try `Miniforge3` then `Miniconda3`.

## A. One-time access (about 30 minutes, plus ARC's approval)

1. **ARC account** — request it at https://arc.vt.edu/account with your VT PID.
2. **Allocation** — as faculty you are a PI and can create your own:
   https://coldfront.arc.vt.edu → *Projects* → *Add a Project* (title e.g. "Lösch HTR", one-paragraph description,
   department) → *Request Resource Allocation* → *Compute (free)*. Use the "create an account name" link and pick a
   short Slurm account name. **Done 16 Dec 2026: account `loesch_htr`, Active (2.0M).** The free tier is 2,000,000 units a month per PI, far more than this needs.
3. **Network** — be on the VT network or the VT SSL VPN; you log in with PID, password and Duo.

## B. Log in

- Browser (easiest): https://ood.arc.vt.edu → *Clusters* → *Falcon shell access*. *Files* there is how you upload.
- Or terminal: `ssh <PID>@falcon1.arc.vt.edu` (or `falcon2`).

## C. Get the code onto ARC

The repo is private, so the simplest route is: GitHub → *Code* → *Download ZIP* on your PC, upload the zip in
OnDemand *Files* to your home folder, then in the Falcon shell:
```bash
cd ~ && unzip loesch-htr-main.zip && mv loesch-htr-main loesch-htr
```

## D. Build the Python environment (once, about 15 minutes)

ARC asks for environments to be built on the node type that will use them, so do it inside a short GPU job:
```bash
salloc --account=loesch_htr --partition=l40s_normal_q --gres=gpu:1 --cpus-per-task=4 --time=1:00:00
srun --pty bash
bash ~/loesch-htr/arc/setup_env.sh      # creates ~/envs/htr and caches the base model in ~/hf_cache
exit; exit
```
The last lines should print `CUDA available: True | NVIDIA L40S` and `base model cached`.

## E. Smoke test (2 minutes; do this now, before the ground truth exists)

```bash
cd ~ && sbatch ~/loesch-htr/arc/smoke_test.sbatch
squeue -u $USER                 # wait until it disappears
cat htr-smoke-*.out             # should end with "model loads and runs on NVIDIA L40S"
```

## F. The real training run (after steps 4–5: aligned and reviewed ground truth)

1. On your PC, cut the line images from the reviewed PAGE XML (Claude prepares the exact command):
   `python scripts/make_lines.py data/split.csv <reviewed PAGE XML dir> C:\Users\bieri\OneDrive\Archives\10_Persons lines`
   then zip the `lines` folder (a few tens of MB).
2. Upload `lines.zip` to `/scratch/<PID>/htr/` (OnDemand *Files*, or `scp lines.zip <PID>@datatransfer.arc.vt.edu:/scratch/<PID>/htr/`) and unzip it there.
3. Start training and watch it:
   ```bash
   sbatch ~/loesch-htr/arc/train.sbatch
   squeue -u $USER
   tail -f htr-train-*.out          # CER on the test letters is printed after every epoch
   ```
4. When it ends, download `scores.json` and `test_predictions.tsv` from the `model_<date>` folder it names, and send
   them back (step 7). Copy the model folder to `/projects` or OneDrive if you want to keep it: scratch is for working data.

## Cost

One pilot run is about one GPU-hour (estimate), charged to the free allocation. The `*_preemptable_q` partitions are
not charged at all but a job there can be stopped part-way; fine for the smoke test, not for training.
