"""Run a module on one CPU at idle priority. Does not start a background service.

Usage: python -m tools.low_cpu --module unittest discover -s tests -q
       python -m tools.low_cpu --module demo --input examples/exif.jpg --all
"""
import argparse
import os
import runpy
import sys


def limit_process():
    os.environ['PHOTOGUARD_CPU_THREADS'] = '1'
    for key in ('OMP_NUM_THREADS','OPENBLAS_NUM_THREADS','MKL_NUM_THREADS','NUMEXPR_NUM_THREADS'):
        os.environ[key] = '1'
    if sys.platform == 'win32':
        import ctypes
        from ctypes import wintypes
        kernel = ctypes.WinDLL('kernel32',use_last_error=True)
        kernel.GetCurrentProcess.restype = wintypes.HANDLE
        handle = kernel.GetCurrentProcess()
        mask, system_mask = ctypes.c_size_t(), ctypes.c_size_t()
        kernel.GetProcessAffinityMask.argtypes = [wintypes.HANDLE,ctypes.POINTER(ctypes.c_size_t),ctypes.POINTER(ctypes.c_size_t)]
        kernel.SetProcessAffinityMask.argtypes = [wintypes.HANDLE,ctypes.c_size_t]
        kernel.SetPriorityClass.argtypes = [wintypes.HANDLE,wintypes.DWORD]
        if not kernel.GetProcessAffinityMask(handle,ctypes.byref(mask),ctypes.byref(system_mask)):
            raise ctypes.WinError(ctypes.get_last_error())
        one_cpu = mask.value & -mask.value
        if not kernel.SetProcessAffinityMask(handle,one_cpu) or not kernel.SetPriorityClass(handle,0x40):
            raise ctypes.WinError(ctypes.get_last_error())
    else:
        if hasattr(os,'sched_getaffinity'):
            os.sched_setaffinity(0,{min(os.sched_getaffinity(0))})
        os.nice(15)
    print('PhotoGuard: one CPU, idle/low priority, one inference thread.',flush=True)


def main():
    parser=argparse.ArgumentParser(description=__doc__)
    parser.add_argument('--module',required=True)
    args, remainder=parser.parse_known_args()
    limit_process()
    sys.argv=[args.module]+remainder
    runpy.run_module(args.module,run_name='__main__')


if __name__=='__main__':
    main()
