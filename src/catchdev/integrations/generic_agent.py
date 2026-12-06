"""Generic agent file contract."""
from pathlib import Path
from ..ai.service import write_agent_package
from ..ai.service import accept_repair

def create_request(directory, evidence): return write_agent_package(directory,"repair",evidence)
def validate_and_apply(path,evidence,repo,approved=False): return accept_repair(evidence,path,repo,approved=approved)
