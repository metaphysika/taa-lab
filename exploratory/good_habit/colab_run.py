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
# The approved type and the exact device names that count as it. A substring test would
# also accept an L40 or L40S. T4 was added for the parity job (Chris, 2026-12-01): no L4 or
# A100 could be had in about three hours of trying, Colab kept handing out a T4, and the
# Kaggle reference ran on a T4, so a Colab T4 leaves only the platform different. Colab's
# driver names it "Tesla T4" (seen in the wrong_gpu refusal of 2026-12-01).
ACCELERATORS = {'L4': ['NVIDIA L4'], 'T4': ['Tesla T4']}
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
# Colab ships a torchvision built for a newer torch; with the Kaggle torch it fails to import,
# and transformers and peft fail with it (setup rehearsal, 2026-12-01). A torchvision already
# on the machine is replaced by the build made for this torch; none is added if none is there.
TORCHVISION_BUILD = '0.26.0+cu130'
# The one hash of the Kaggle model copy that a finished run recorded
# (base_model_identity in the Kaggle dry-run events). The full file list is
# bound at staging from a hash list of the Kaggle copy.
KAGGLE_CONFIG_SHA256 = '39172c4124d3470341bbbb25f2926fd97edf68f0fe3a9fa4cde6acb9b7ed2cc6'
KAGGLE_REFERENCE = dict(
    results_folder='results/2026-11-29 v0.24.116 gemma3-12b-none r1 good-habit-dryrun e765c847',
    repo_commit='e765c847a4c37c49fae3df05745840fa2c01bc10',
    accelerator='NvidiaTeslaT4', torch=TORCH_BUILD,
    seconds_per_training_step=37.1, peak_allocated_bytes=9_250_000_000,
    # The three files a Colab run is compared with, as committed (SHA-256 of the bytes with
    # Windows line endings turned back into plain ones; equal to the folder's MANIFEST.sha256).
    sha256={
        'report.json': '3f59b3cabe2c5ff894811ecbb70f4a0ef9ecda94db16fd1fae22d545e5d8ad90',
        'events.jsonl': '973c4cf4bc32870294651bbf4972f6d0b1516c803b78edf68b9b34976b0fc623',
        'public_transcripts.jsonl': 'e82e5a7d6ede985aa15f83f5914923445ba2617b5f9c4d88aeb1110792806deb',
    },
)
# Fixed before any Colab run. Every start makes its own job folder, named with a
# random session id, so no start can write over another. A start is refused when it
# can see any earlier job folder, and a run that sees a second folder at any time
# stops as a duplicate. Drive cannot give a claim that is exclusive across two
# machines, so the plan does not promise one.
DROPPED_TAB = dict(
    action='stop',
    looks_dropped=('status.json says "running" and its heartbeat is older than stale_seconds; '
                   'this is a sign for a person, and the runner never acts on it. A dropped tab '
                   'stops the person, not necessarily the process: it may still be training'),
    reading=('A job is started once per approval. If the tab or runtime drops, nobody starts '
             'it again: its files are kept, the runner refuses a further start while it can '
             'see the first job folder, and Claude goes to Chris. A dropped tab does not prove '
             'the old runtime stopped, so a person confirms it was deleted before any new '
             'approval. A new start needs a new approval, which makes a new stage folder. '
             'Resuming from a Drive checkpoint is not built and needs its own design, a test '
             'that restores from the Drive copy, and review.'),
    duplicate_start=('If two job folders for one job are ever visible, every run that sees '
                     'both stops with reason duplicate_start and none may be read as complete.'),
)


# What this job keeps. The Kaggle dry run deleted checkpoint 15 and its optimizer files
# after the comparison; this job deletes nothing.
OUTPUTS = dict(
    deleted='nothing',
    copied_to_drive=['checkpoints/resumed/checkpoint-15 (every file the trainer saved, including '
                     'optimizer, scheduler, scaler, and random-state files)',
                     'adapters/resumed/adapter', 'adapters/uninterrupted/adapter'],
    each_copy='hash-checked, with a CHECKPOINT_OK.json list written last',
    left_on_the_colab_machine='the local training folders and the base-model copy, until the '
                              'runtime is deleted',
)


def sequence():
    """The Kaggle dry-run plan without the two lines that describe Kaggle itself."""
    return {key: value for key, value in dry_run.plan().items()
            if key not in ('platform', 'outputs')}


# How a result is accepted. This text is inside the binding (settings) and is printed in the plan.
ACCEPTANCE_RULE = ('One job at a time, started once, in one tab. A job counts as complete only if '
                   'the stage folder in Drive holds exactly one folder for it and that folder\'s '
                   'public/report.json says "complete" and names this binding. Two or more job '
                   'folders: no result counts. Anything else: stop and go to Chris.')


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
        platform=PLATFORM, accelerator=accelerator, gpu_names=ACCELERATORS[accelerator],
        visible_gpus=1, internet=True,
        hub_offline=True, stack=STACK, wheels=WHEELS, torch_index=TORCH_INDEX,
        torch_build=TORCH_BUILD, torch_cuda=TORCH_CUDA, torchvision_build=TORCHVISION_BUILD,
        sealed_material=False,
        sequence=sequence(),
        sequence_note=('The steps and settings of the Kaggle dry run, unchanged. The Kaggle plan\'s '
                       'own "platform" and "outputs" lines are left out, because they describe '
                       'Kaggle; this route and what this job keeps are stated in this binding.'),
        outputs=OUTPUTS,
        drive=dict(folder=DRIVE_FOLDER, model_folder=MODEL_FOLDER,
                   checkpoint_steps=CHECKPOINT_STEPS,
                   checkpoint_mirror='every saved checkpoint is copied to Drive and hash-checked',
                   status_file='status.json', heartbeat_seconds=HEARTBEAT_SECONDS),
        dropped_tab=dict(DROPPED_TAB, stale_seconds=STALE_SECONDS, settle_seconds=SETTLE_SECONDS),
        acceptance_rule=ACCEPTANCE_RULE,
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
                'Refuse to start if any job folder for this job is visible in Drive (one start per '
                'approval); stop as a duplicate if a second one ever appears.',
                'Verify the receipt, the Colab route, the source hashes, and the settings.',
                'Install the pinned packages, then check versions, the exact torch build, and '
                'package-internals hashes.',
                'Require a runtime with exactly one GPU (counted in the driver listing, so a hidden '
                'second GPU is refused) whose name is on the approved list; record GPU, driver, '
                'CUDA, and packages.',
                'Copy the base model from Drive into a new empty folder; the files must match the '
                'bound hash list exactly, with nothing extra and no links.',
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
        launch_rule=ACCEPTANCE_RULE,
        double_run_rule=('Never run a job here that is also approved on Kaggle unless the Kaggle '
                         'job was cancelled, confirmed unused, and approved afresh.'),
    )
