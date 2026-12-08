"""Local-only measurement-check stage, using Job A's staging layout and notebook."""
import argparse
from pathlib import Path
from . import job_a_check_run as profile
from .job_a_stage import stage as job_a_stage


def stage(output, commit, owner):
    return job_a_stage(output,commit,owner,profile=profile)


def main():
    p=argparse.ArgumentParser(description=__doc__)
    p.add_argument('--output',type=Path,required=True)
    p.add_argument('--commit',required=True)
    p.add_argument('--owner',required=True)
    a=p.parse_args()
    print(profile.approval(stage(a.output,a.commit,a.owner)))


if __name__ == '__main__':
    main()
