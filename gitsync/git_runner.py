import os
import subprocess
import logging
from pathlib import Path
from typing import List, Optional, Union, Dict

logger = logging.getLogger("gitsync.git_runner")


class GitCommandError(Exception):
    """Exception raised when a Git command returns a non-zero exit status."""

    def __init__(self, cmd: List[str], returncode: int, stdout: str, stderr: str):
        self.cmd = cmd
        self.returncode = returncode
        self.stdout = stdout
        self.stderr = stderr
        message = f"Git command '{' '.join(cmd)}' failed with exit code {returncode}.\nStderr: {stderr.strip()}"
        super().__init__(message)


class GitRunner:
    """Encapsulates subprocess execution of Git commands."""

    def __init__(self, default_timeout: int = 600):
        self.default_timeout = default_timeout

    def run(
        self,
        args: List[str],
        cwd: Optional[Union[str, Path]] = None,
        check: bool = True,
        timeout: Optional[int] = None,
        extra_env: Optional[Dict[str, str]] = None,
        stream_output: bool = False
    ) -> subprocess.CompletedProcess:
        """Executes a git command with given arguments."""
        cmd = ["git"] + args
        env = os.environ.copy()
        env["GIT_TERMINAL_PROMPT"] = "0"
        if extra_env:
            env.update(extra_env)

        exec_timeout = timeout if timeout is not None else self.default_timeout
        cwd_str = str(cwd) if cwd else None
        logger.debug(f"Executing: {' '.join(cmd)} (cwd: {cwd_str})")

        if stream_output:
            import sys
            import select
            try:
                process = subprocess.Popen(
                    cmd,
                    cwd=cwd_str,
                    stdout=subprocess.PIPE,
                    stderr=subprocess.PIPE,
                    text=False,
                    env=env,
                    bufsize=0
                )
                stdout_bytes = bytearray()
                stderr_bytes = bytearray()

                pipes = [process.stdout, process.stderr]
                while process.poll() is None or any(pipes):
                    rlist, _, _ = select.select([p for p in pipes if p], [], [], 0.1)
                    for pipe in rlist:
                        chunk = pipe.read(4096)
                        if not chunk:
                            pipes.remove(pipe)
                            continue
                        if pipe is process.stderr:
                            stderr_bytes.extend(chunk)
                            sys.stderr.buffer.write(chunk)
                            sys.stderr.buffer.flush()
                        elif pipe is process.stdout:
                            stdout_bytes.extend(chunk)
                            if logger.isEnabledFor(logging.DEBUG):
                                sys.stdout.buffer.write(chunk)
                                sys.stdout.buffer.flush()

                if process.stdout:
                    process.stdout.close()
                if process.stderr:
                    process.stderr.close()

                returncode = process.poll() or 0
                out_str = stdout_bytes.decode(errors="replace")
                err_str = stderr_bytes.decode(errors="replace")
                res = subprocess.CompletedProcess(cmd, returncode, out_str, err_str)
            except Exception as e:
                logger.debug(f"Popen unbuffered streaming fallback: {e}")
                res = subprocess.run(
                    cmd,
                    cwd=cwd_str,
                    stdout=subprocess.PIPE,
                    stderr=subprocess.PIPE,
                    text=True,
                    env=env,
                    timeout=exec_timeout
                )
        else:
            res = subprocess.run(
                cmd,
                cwd=cwd_str,
                stdout=subprocess.PIPE,
                stderr=subprocess.PIPE,
                text=True,
                env=env,
                timeout=exec_timeout
            )

        if check and res.returncode != 0:
            raise GitCommandError(
                cmd=cmd,
                returncode=res.returncode,
                stdout=res.stdout,
                stderr=res.stderr
            )

        return res

    def is_git_available(self) -> bool:
        """Checks if git executable is installed and accessible."""
        try:
            res = self.run(["--version"], check=False)
            return res.returncode == 0
        except Exception:
            return False
