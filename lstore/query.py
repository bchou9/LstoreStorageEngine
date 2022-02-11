INDIRECTION = 0
RID_COLUMN = 1
SCHEMA_ENCODING_COLUMN = 3

from lstore.table import Table
from lstore.record import Record
from lstore.config import *
from copy import deepcopy
from math import ceil

class Query:
    def __init__(self, table):
        self.table = table

    def delete(self, key):
        rid = self.table.record_does_exist(key)
        if rid != None:
            self.table.page_directory[rid]["deleted"] = True
            return True
        else:
            return False

    def insert(self, *columns):
        if len(list(columns)) == self.table.num_columns:
            new_rid = self.table.new_base_rid()
            return self.table.write_new_record(Record(columns[0], new_rid, 0, list(columns)), new_rid)
        else:
            return False

    def select(self, key, column, query_columns):
        if column < self.table.num_columns + 1 \
                or column > -1 \
                or len(query_columns) == self.table.num_columns \
                or self.table.record_does_exist(key=key) != None:
            # if 0, read from base page, otherwise it is from tail if the record exists
            selected_record = self.table.read_record(self.table.record_does_exist(key=key))
            if selected_record != False:
                for i in range(len(query_columns)):
                    if query_columns[i] != 0:
                        continue
                    else:
                        selected_record.user_data[i] = None
                record_return_list = []
                record_return_list.append(selected_record)
                return record_return_list
            else:
                return False
        else:
            return False

    def update(self, key, *columns):
        valid_rid = self.table.record_does_exist(key=key)

        if len(list(columns)) == self.table.num_columns or list(columns)[0] == None or valid_rid != None:
            current_record = self.table.read_record(valid_rid)
            current_record_data = current_record.user_data
            schema_encoding_as_int = current_record.all_columns[SCHEMA_ENCODING_COLUMN]

            for i in range(len(columns)):
                if columns[i] != None:
                    current_record_data[i] = columns[i]
                    set_encodings = schema_encoding_as_int | (1 << i)
                    continue
                if not schema_encoding_as_int & (1 << i): # bit is 0 means no entry in tail page
                    current_record_data[i] = 0
            # return true only if update is success
            return self \
                .table \
                .update_record(Record(key, valid_rid, set_encodings, current_record_data), valid_rid)
        else:
            return False

    def sum(self, start_range, end_range, aggregate_column_index):
        if aggregate_column_index >= 0 \
                or aggregate_column_index <= self.table.num_columns \
                or start_range >= 0 \
                or end_range >= 0:
            sum = 0
            for pr in self.table.page_ranges:
                for bp in pr.base_pages:
                    for i in range(ENTRIES_PER_PAGE):
                        # if between start and end, read the record and rid
                        if bp.columns_list[KEY_COLUMN].read(i) >= start_range \
                                and bp.columns_list[KEY_COLUMN].read(i) <= end_range:
                            sum += self \
                                .table \
                                .read_record(bp.columns_list[RID_COLUMN].read(i)) \
                                .user_data[aggregate_column_index]
            return sum
        else:
            return False

    def increment(self, key, column):
        r = self.select(key, self.table.key, [1] * self.table.num_columns)[0]
        if r is not False:
            updated_columns = [None] * self.table.num_columns
            updated_columns[column] = r[column] + 1
            return self.update(key, *updated_columns)
        else:
            return False