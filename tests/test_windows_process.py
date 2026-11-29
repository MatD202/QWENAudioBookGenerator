import os
import subprocess
import sys
import pytest
from audiobook.windows_process import ProcessJob


@pytest.mark.skipif(os.name != "nt", reason="Windows process ownership")
def test_closing_job_terminates_owned_process():
    child = subprocess.Popen([sys.executable, "-c", "import time; time.sleep(30)"],
                             creationflags=subprocess.CREATE_NO_WINDOW)
    job = ProcessJob(child)
    try:
        assert child.poll() is None
        job.close()
        # Windows may report exit code zero when killing on last job-handle close.
        # The guarantee is termination within five seconds, not an exit-code value.
        child.wait(timeout=5)
    finally:
        if child.poll() is None:
            child.kill()
            child.wait()
        job.close()
