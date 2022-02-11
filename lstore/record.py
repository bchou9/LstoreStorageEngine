from datetime import *

class Record:
    def __init__(self, key, rid, schema_encoding, column_values):
        self.primary_key = key
        self.meta_data = [0, rid, int(datetime.now().strftime("%Y%m%d%H%M%S")), schema_encoding]
        self.user_data = column_values
        self.all_columns = self.meta_data + self.user_data