"""The self-test does not inherit how the process that started it runs: the nightly self-review runs unattended
(NOTSKYNET_UNATTENDED=1), and the guard checks then saw that and failed, so no nightly fix could ever be kept."""
import os


def run(check):
    for k in ("NOTSKYNET_UNATTENDED", "NOTSKYNET_WALL"):
        check(f"the self-test does not inherit {k} from whoever started it", k not in os.environ, os.environ.get(k, ""))
