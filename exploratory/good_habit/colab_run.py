"""Plan for good-habit jobs on Google Colab. Importing this module runs nothing.

The only job kind built so far is the public parity and timing job: the same
sequence as the Kaggle dry run (`dry_run.run_dry_run`), on a Colab GPU, so that
training and inference can be compared with the Kaggle evidence. No job kind
here reads sealed material; that waits for the reviewed custody design
(`docs/process/GOOD_HABIT_COLAB_SEALED_CUSTODY_DESIGN_2026-11-30.md`).
"""

from exploratory.k2_kaggle.core import STACK, WHEELS
from exploratory.test1.runner import MODEL_SOURCE

from . import dry_run
from .data import SEEDS
from .training import CHECKPOINT_STEPS

PLATFORM = 'Colab'
ACCELERATORS = ('L4',)
DRIVE_FOLDER = 'taa-good-habit-colab'
MODEL_FOLDER = 'models/gemma-3-12b-it'
PARITY = 'colab-parity'
JOBS = (dict(kind=PARITY, arm='whole-act', seed=SEEDS[0]),)
TIME_LIMITS = {PARITY: 3 * 3600}
ESTIMATED_HOURS = {PARITY: 1.5}
STALE_SECONDS = 1200
SETTLE_SECONDS = 5
HEARTBEAT_SECONDS = 30
TORCH_INDEX = 'https://download.pytorch.org/whl/cu130'
# The exact build the Kaggle dry run recorded; "2.11.0" alone would accept another CUDA build.
TORCH_BUILD = STACK['torch'] + '+cu130'
TORCH_CUDA = '13.0'
# The one hash of the Kaggle model copy that a finished run recorded
# (base_model_identity in the Kaggle dry-run events). The full file list is
# bound at staging from a hash list of the Kaggle copy.
KAGGLE_CONFIG_SHA256 = '39172c4124d3470341bbbb25f2926fd97edf68f0fe3a9fa4cde6acb9b7ed2cc6'
KAGGLE_REFERENCE = dict(
    results_folder='results/2026-11-29 v0.24.116 gemma3-12b-none r1 good-habit-dryrun e765c847',
    repo_commit='e765c847a4c37c49fae3df05745840fa2c01bc10',
    accelerator='NvidiaTeslaT4', torch=TORCH_BUILD,
    seconds_per_training_step=37.1, peak_allocated_bytes=9_250_000_000,
)
# Fixed before any Colab run. A job folder in Drive is claimed once. The runner
# never starts a job a second time, whatever state it is in: a heartbeat can
# show that progress stopped, but cannot prove the old runtime has ended.
DROPPED_TAB = dict(
    action='stop',
    looks_dropped=('status.json says "running" and its heartbeat is older than stale_seconds; '
                   'this is a sign for a person, and the runner never acts on it'),
    reading=('A job is started once per approval. If the tab or runtime drops, the job stops '
             'there: its files are kept, the runner refuses any further start in that folder, '
             'and Claude goes to Chris. A new start needs a new approval, which makes a new '
             'folder. Resuming from a Drive checkpoint is not built and needs its own design, '
             'a test that restores from the Drive copy, and review.'),
)


def label(job):
    return job['kind']


def select_jobs(jobs):
    if (not isinstance(jobs, (tuple, list)) or not jobs
            or any(job not in JOBS for job in jobs) or any(jobs.count(job) != 1 for job in jobs)):
        raise ValueError('select an ordered subset of distinct Colab jobs')
    return list(jobs)


def settings(accelerator):
    if accelerator not in ACCELERATORS:
        raise ValueError('unplanned Colab accelerator')
    return dict(
        platform=PLATFORM, accelerator=accelerator, visible_gpus=1, internet=True,
        hub_offline=True, stack=STACK, wheels=WHEELS, torch_index=TORCH_INDEX,
        torch_build=TORCH_BUILD, torch_cuda=TORCH_CUDA,
        sealed_material=False,
        sequence=dry_run.plan(),
        sequence_note=('The Kaggle dry-run sequence, unchanged; its "platform" line names '
                       'where the sequence was first run, not this route.'),
        drive=dict(folder=DRIVE_FOLDER, model_folder=MODEL_FOLDER,
                   checkpoint_steps=CHECKPOINT_STEPS,
                   checkpoint_mirror='every saved checkpoint is copied to Drive and hash-checked',
                   status_file='status.json', heartbeat_seconds=HEARTBEAT_SECONDS),
        dropped_tab=dict(DROPPED_TAB, stale_seconds=STALE_SECONDS, settle_seconds=SETTLE_SECONDS),
        time_limits_seconds=TIME_LIMITS, colab_session_hours=12,
        kaggle_reference=KAGGLE_REFERENCE,
    )


def describe(jobs, commit):
    plan = []
    for job in jobs:
        kind = job['kind']
        plan.append(dict(
            job, time_limit_seconds=TIME_LIMITS[kind], estimated_gpu_hours=ESTIMATED_HOURS[kind],
            steps=[
                'Refuse to start if this job folder already exists in Drive (one start per approval).',
                'Verify the receipt, the Colab route, the source hashes, and the settings.',
                'Install the pinned packages, then check versions, the exact torch build, and '
                'package-internals hashes.',
                'Require exactly one GPU of the approved type; record GPU, driver, CUDA, and packages.',
                'Copy the base model from Drive into a fresh folder; the files must match the '
                'bound hash list exactly, with nothing extra.',
                'Run the Kaggle dry-run sequence: untrained public practice and probe; 30-step '
                'toy training saved at step 15, reloaded, and continued; the same 30 steps '
                'unbroken; compare the two adapters; toy adapter on 12 public episodes.',
                'Copy each checkpoint and adapter to Drive with a hash list. Nothing is deleted.',
            ],
            results_folder=f'YYYY-MM-DD v0.24.<n> gemma3-12b-none r1 good-habit-{label(job)} {commit[:8]}',
        ))
    return dict(
        jobs=plan,
        estimate_basis=('Kaggle T4 took 57 minutes for this sequence; the Colab time is unknown '
                        'until this job runs, and copying the model from Drive adds to it.'),
        launch_rule=('One job at a time, started once, in one tab. Judge a job only by its public/report.json status. '
                     'If it is not "complete", stop and go to Chris.'),
        double_run_rule=('Never run a job here that is also approved on Kaggle unless the Kaggle '
                         'job was cancelled, confirmed unused, and approved afresh.'),
    )
