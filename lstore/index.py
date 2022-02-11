"""
A data structure holding indices for various columns of a table. 
Key column should be indexd by default, other columns can be indexed through this object. 
Indices are usually B-Trees, but other data structures can be used as well.
"""

from BTrees.OOBTree import OOBTree

class Index:

    def __init__(self, table):
        # One index for each table. All our empty initially.
        # [{key: [rid]}, {value1: [rid1, rid2]}, {}]
        self.indices = [{} for _ in range(table.num_columns)]
        self.btrees = [OOBTree() for _ in range(table.num_columns)]

    """
    # returns the location of all records with the given value on column "column"
    """

    def locate(self, column, value):
        # old approach with {}
        # Receive value and column, then return RID
        #if value not in self.indices[column]:
        #    return None
        #return self.indices[column][value]

        if not self.btrees[column].has_key(value):
            return None
        return self.btrees[column].get(value)
        

    """
    # Returns the RIDs of all records with values in column "column" between "begin" and "end"
    """

    def locate_range(self, begin, end, column):
        # Generate all value in the range

        # old approach with {}
        #all_rids_in_range = []
        #all_values = [i for i in range(begin, end + 1)]
        #for val in all_values:
        #    if self.locate(column, val) is None:
        #        continue
        #    all_rids_in_range.extend(self.locate(column, val))
        #return all_rids_in_range

        all_rids_in_range =  self.btrees[column].values(min=begin,max=end)
        rids = []
        for rid in all_rids_in_range:
            for r in rid:
                rids.append(r)
        return rids

    """
    # optional: Create index on specific column
    """

    def create_index(self, column_number):
        pass

    """
    # optional: Drop index of specific column
    """

    def drop_index(self, column_number):
        pass
