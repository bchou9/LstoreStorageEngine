"""
A data structure holding indices for various columns of a table. Key column should be indexed by default, other columns 
can be indexed through this object. Indices are usually B-Trees, but other data structures can be used as well.
"""
class IndividualInd:
    def __init__(self, table, column_number):
        self.index = {}

    def IIIGet(self, value):
        return self.index.get(value)

    def IIIInsert(self, value, new_rid):
        self.index[value] = (self.index.get(value) or []) + [new_rid]

    def IIIUpdate(self, new_value, old_value, base_rid):
        self.index[old_value].remove(base_rid)
        self.index[new_value] = (self.index.get(new_value) or []) + [base_rid]

    def IIIDelete(self, value, deleted_rid):
        self.index[value].remove(deleted_rid)


class Index:
    def __init__(self, table):
        self.indices = [None] * table.num_columns
        self.table = table

    def create_default_primary_index(self):
        self.indices[0] = IndividualInd(self.table, 0)

    def get_index_for_column(self, column):
        return self.indices[column]