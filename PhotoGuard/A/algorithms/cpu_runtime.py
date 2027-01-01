"""Thread settings affect this Python process only; no system-wide changes."""
import os


def cpu_threads():
    value = int(os.environ.get("PHOTOGUARD_CPU_THREADS", "1"))
    if not 1 <= value <= 4:
        raise ValueError("PHOTOGUARD_CPU_THREADS must be between 1 and 4")
    return value


def configure_environment():
    value = str(cpu_threads())
    for key in ("OMP_NUM_THREADS", "OPENBLAS_NUM_THREADS", "MKL_NUM_THREADS",
                "NUMEXPR_NUM_THREADS", "VECLIB_MAXIMUM_THREADS"):
        os.environ[key] = value


def configure_opencv():
    import cv2
    # The C workbench configures the process before starting parallel calls.
    # Never reset OpenCV's global pool while the other detector is using it.
    threads = cpu_threads()
    if cv2.getNumThreads() != threads:
        cv2.setNumThreads(threads)


def configure_torch():
    import torch
    # Ultralytics' CPU device selection otherwise resets this to its own default.
    import ultralytics.utils.torch_utils as torch_utils
    torch_utils.NUM_THREADS = cpu_threads()
    torch.set_num_threads(cpu_threads())
    try:
        torch.set_num_interop_threads(1)
    except RuntimeError:
        pass  # PyTorch permits setting interop threads only before parallel work.
