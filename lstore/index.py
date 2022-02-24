from lstore.page import *
from lstore.helpers import *
import math

"""
A data structure holding indices for various columns of a table. Key column should be indexed by default, other columns 
can be indexed through this object. Indices are usually B-Trees, but other data structures can be used as well.
"""


class IndividualIndex:

    def __init__(self, table, column_number):
        # a map between column value and RID
        self.index = {}

#        table.bufferpool.commit_all_frames()


    def get(self, value):
        """
        returns set of rids containing given value
        """
        return self.index.get(value)

    def insert(self, value, new_rid):
        self.index[value] = (self.index.get(value) or []) + [new_rid]

    def update(self,new_value,old_value, base_rid):
        # remove base rid from the old value's entry
        self.index[old_value].remove(base_rid)
        # add base rid to new value's entry
        self.index[new_value] = (self.index.get(new_value) or []) + [base_rid]

    def delete(self, value, deleted_rid):
        self.index[value].remove(deleted_rid)


class Index:

    def __init__(self, table):
        # One index for each table. All our empty initially.
        self.indices = [None] * table.num_columns
        self.table = table

    def create_default_primary_index(self):
        self.create_index(0)

    def get_index_for_column(self,column):
        """
        # returns the IndividualIndex for given column
        """
        return self.indices[column]

    def create_index(self, column_number):
        """
        # optional: Create index on specific column
        """
        self.indices[column_number] = IndividualIndex(self.table,column_number)

    def drop_index(self, column_number):
        """
        # optional: Drop index of specific column
        """
        if column_number == 0:
            # print('you cannot remove the primary key index')
            return
        self.indices[column_number] = None
