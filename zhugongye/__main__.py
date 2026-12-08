"""`python -m zhugongye` 的入口。"""

from zhugongye import main
from zhugongye.utils import frozen

if __name__ == "__main__":
    frozen.fix_cwd_for_frozen_execution()
    main()