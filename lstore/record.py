from datetime import *

from lstore.config import *


class Record:
    def __init__(self, key, rid, base_rid, schema_encoding, column_values):
        self.meta_data = [INDIRECTION, rid, base_rid, int(datetime.now().strftime("%Y%m%d%H%M%S")), schema_encoding]
        self.key = key
        self.all_columns = self.meta_data + column_values
        self.columns = column_values
