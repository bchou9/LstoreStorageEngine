from lstore.config import *
from math import *
from datetime import *
import time
import struct

class Page:
    def __init__(self, column_num):
        self.num_records = 0
        self.column_num = column_num
        self.data = bytearray(PAGE_SIZE)

    def write(self, value, row) -> bool:
        if row > ENTRIES_PER_PAGE:
            return False
        else:
            rowByteAddr = row * PAGE_RECORD_SIZE
            self.data[rowByteAddr:(rowByteAddr + PAGE_RECORD_SIZE)] = value.to_bytes(PAGE_RECORD_SIZE, "big")
            self.num_records += 1
            return True

    def read(self, row) -> int:
        return int.from_bytes(self.data[row * PAGE_RECORD_SIZE:(row * PAGE_RECORD_SIZE + PAGE_RECORD_SIZE)], "big")