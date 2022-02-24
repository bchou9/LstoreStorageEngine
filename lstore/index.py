"""
A data structure holding indices for various columns of a table. Key column should be indexed by default, other columns 
can be indexed through this object. Indices are usually B-Trees, but other data structures can be used as well.
"""
from BTrees.IOBTree import IOBTree

class Index:
    def __init__(self, table):
        # One index for each table. All our empty initially.
        # [{key: [rid]}, {value1: [rid1, rid2]}, {}]
        #self.indices = [{} for _ in range(table.num_columns)]
        self.btrees = [IOBTree() for _ in range(table.num_columns)]
        self.btrees = [None] * table.num_columns

    """
    # returns the location of all records with the given value on column "column"
    """
    def locate(self, column, value):
        if not self.btrees[column].has_key(value):
            return None
        return self.btrees[column].get(value)
        

    """
    # Returns the RIDs of all records with values in column "column" between "begin" and "end"
    """
    def locate_range(self, begin, end, column):
        # Generate all value in the range

        all_rids_in_range =  self.btrees[column].values(min=begin,max=end)
        rids = []
        for rid in all_rids_in_range:
            for r in rid:
                rids.append(r)
        return rids

    def delete(self, columns):
        rid = self.btrees[0].get(columns[0])[0]
        self.btrees[0].__delitem__(columns[0])
        for i in range(1, len(self.btrees)):
            rids = self.btrees[i].get(columns[i])
                
            #print(rid)
            #print(rids)

            #if rids is not None:
                #if rid in rids:
                    #print("ok")

            if rids is not None and rid in rids:
                if len(rids) == 1:
                    self.btrees[i].__delitem__(columns[i])
                else:
                    rids.remove(rid)
            else:
                #print("why does this happen???")
                pass

    def update(self, key, curcol, newcol):
        rid = self.btrees[0].get(key)[0]
        for i in range(len(newcol)):
                if newcol[i] is None:
                    continue
                else:
                    rids = self.btrees[i].get(curcol[i])
                    #print(rids)
                    #print(rid)
                    if rids is not None and rid in rids:
                        #print("ok")
                        if len(rids) == 1:
                            self.btrees[i].__delitem__(curcol[i])
                        else:
                            rids.remove(rid)

                        if not self.btrees[i].has_key(newcol[i]):
                            self.btrees[i].insert(newcol[i], [rid])
                        else:
                            val = self.btrees[i].get(newcol[i])
                            val.append(rid)
                    else:
                        #print("why does this happen???")
                        pass
                        

    # used for debugging    
    def len(self):
        res = []
        for b in self.btrees:
            if b.__len__() == 0:
                res.append(0)
            else:
                tot = 0
                for i in range(b.__len__()):
                    tot += b.values()[i].__len__()
                res.append(tot)
        return res

    """
    # optional: Create index on specific column
    """
    def create_index(self, column_number):
        self.btrees[column_number] = IOBTree()

    """
    # optional: Drop index of specific column
    """
    def drop_index(self, column_number):
        self.btrees[column_number] = None