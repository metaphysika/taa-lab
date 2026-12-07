"""Scripted local papermill check using Job A's Kaggle-style rehearsal."""
import argparse
from pathlib import Path
from . import job_a_check_run as profile
from .job_a_rehearse import rehearse as job_a_rehearse


def rehearse(stage, output):
    return job_a_rehearse(stage,output,profile=profile)


if __name__ == '__main__':
    p=argparse.ArgumentParser(description=__doc__)
    p.add_argument('stage',type=Path)
    p.add_argument('output',type=Path)
    a=p.parse_args()
    rehearse(a.stage,a.output)
