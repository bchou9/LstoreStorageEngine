from lstore.table import *
from lstore.index import *
from lstore.record import *
from lstore.config import *
from copy import deepcopy
from math import ceil
import threading

class Query:
    def __init__(self, table):
        self.table = table     

    def delete(self, key):
        rid = self.table.record_does_exist(key)
        if rid != None:
            record = self.table.read_record(rid)
            for i in range(len(record.columns)):
                if self.table.index.indices[i] != None:
                    self.table.index.get_index_for_column(i).IIIDelete(record.columns[i], rid)
            self.table.page_directory[rid]["deleted"] = True
            return True
        else:
            return False

    def insert(self, *columns):
        new_rid = self.table.new_base_rid()
        if not self.table.write_new_record(Record(columns[INDIRECTION], new_rid, new_rid, 0, list(columns)), new_rid):
            return False
        else:
            for i in range(len(list(columns))):
                if self.table.index.get_index_for_column(i):
                    self.table.index.get_index_for_column(i).IIIInsert(list(columns)[i], new_rid)
            return True

    def select(self, key, column, query_columns):
        if column <= self.table.num_columns and column > -1 and len(query_columns) == self.table.num_columns:
            record_return_list = []
            for rid in self.table.records_with_rid(column, key):
                selected_record = self.table.read_record(rid)
                if selected_record != False:
                    for i in range(len(query_columns)):
                        if query_columns[i] == 0:
                            selected_record.user_data[i] = None
                        else:
                            continue
                    record_return_list.append(selected_record)
                else:
                    return False
            return record_return_list
        else:
            return False

    def update(self, key, *columns):
        valid_rid = self.table.record_does_exist(key=key)
        if valid_rid == None or list(columns)[0]:
            return False
        self.table.merge(valid_rid)

        current_record = self.table.read_record(valid_rid)
        schema_encoding_as_int = current_record.all_columns[SCHEMA_ENCODING_COLUMN]
        current_record_data = current_record.columns

        set_encode = 0
        for i in range(len(columns)):
            if columns[i] != None:
                set_encode = schema_encoding_as_int | (1 << i)
                current_record_data[i] = columns[i]
                continue
            else:
                if not schema_encoding_as_int & (1 << i):
                    current_record_data[i] = 0 # 0 no entry in tail page
                else:
                    continue

        # TODO: M2 tester doesn't select non-primary keys
        for i in range(len(list(columns))):
            if list(columns)[i]:
                if self.table.index.get_index_for_column(i):
                    #ZZ TODO update issue to FIX
                    self.table.index.get_index_for_column(i).update(list(columns)[i], current_record.columns[i], current_record.meta_data[RID_COLUMN])
        return self.table.update_record(Record(key, None, valid_rid, set_encode, current_record_data), valid_rid)

    def sum(self, start_range, end_range, aggregate_column_index):
        sum_col = 0
        for rid in self.table.page_directory:
            if self.table.page_directory.get(rid).get('is_base_record') and not self.table.page_directory.get(rid).get('deleted'):
                record = self.table.read_record(rid)
                if start_range <= record.all_columns[KEY_COLUMN] <= end_range:
                    sum_col += record.columns[aggregate_column_index]
        return sum_col

    def increment(self, key, column):
        r = self.select(key, self.table.key, [1] * self.table.num_columns)[0]
        if r is not False:
            updated_columns = [None] * self.table.num_columns
            updated_columns[column] = r[column] + 1
            u = self.update(key, *updated_columns)
            return u
        else:
            return False