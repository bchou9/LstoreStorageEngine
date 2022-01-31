from struct import pack

class Page:

    def __init__(self, id):
        self.id = id
        self.num_records = 0
        # One page can contain 1024 records
        self.data = bytearray(4096)

    def has_capacity(self) -> bool:
        # Let's assume that each record is 4 bytes
        return (4096 - (self.num_records * 4)) > 0

    def write(self, value):
        if self.has_capacity() <= 0:
            raise MemoryError("No more memory space left in this page")
        offset = self.num_records
        # Interger = 4 bytes, so break it down to four individual arrays
        byte_data = pack("!i", value)
        for i in range(4):
            self.data[(offset * 4) + i] = byte_data[i]
        self.num_records += 1
        return offset

