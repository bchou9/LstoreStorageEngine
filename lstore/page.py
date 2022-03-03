from lstore.config import *

class Page:

    def __init__(self, column_num):
        self.num_records = 0
        self.column_num = column_num
        self.data = bytearray(PAGE_SIZE)

    def write(self, value, row) -> bool:
        if row > ENTRIES_PER_PAGE:  # row number is larger than 511
            return False

        self.data[row * PAGE_RECORD_SIZE:(row * PAGE_RECORD_SIZE + PAGE_RECORD_SIZE)] = value.to_bytes(8, 'big')
        self.num_records += 1
        return True

    def read(self, row) -> int:
        return int.from_bytes(self.data[row * PAGE_RECORD_SIZE:(row * PAGE_RECORD_SIZE + PAGE_RECORD_SIZE)], "big")


    # def read_from_disk(self, path_to_page: str, column: int) -> bool:
    #      bin_file = open(path_to_page, "rb")
    #      bin_file.seek(column * PAGE_SIZE)
    #      self.data = bytearray(bin_file.read(PAGE_SIZE))
    #      bin_file.close()
    #      return True

def read_from_disk(path_to_page: str, all_columns: list) -> bool:
    bin_file = open(path_to_page, "rb")
    for i in range(len(all_columns)):
        # bin_file.seek(i * PAGE_SIZE)
        all_columns[i].data = bytearray(bin_file.read(PAGE_SIZE))
    bin_file.close()
    return True

def write_to_disk(path_to_page: str, all_columns: list):
    bin_file = open(path_to_page, "wb")
    for i in range(len(all_columns)):
        bin_file.write(all_columns[i].data)
    bin_file.close()

    # print(path_to_page)
    # for i in range(len(all_columns)):
    #     print(f"Col #{i + 1}", end=': ')
    #     for j in range(ENTRIES_PER_PAGE):
    #         print(int.from_bytes(all_columns[i].data[j * PAGE_RECORD_SIZE:(j * PAGE_RECORD_SIZE + PAGE_RECORD_SIZE)], "big"), end=" ")
    #     print('')
        