from datetime import *

class Record:
    def __init__(self, key, rid, schema_encoding, column_values):
        self.rid = rid
        self.key = key
        self.columns = column_values
        self.meta_data = [0, rid, int(datetime.now().strftime("%Y%m%d%H%M%S")), schema_encoding]
        self.all_columns = self.meta_data + column_values