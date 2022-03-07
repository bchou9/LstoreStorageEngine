from lstore.table import Table, Record
from lstore.index import Index

class Transaction:

    """
    # Creates a transaction object.
    """
    def __init__(self):
        self.queries = []
        self.table = None
        pass

    """
    # Adds the given query to this transaction
    # Example:
    # q = Query(grades_table)
    # t = Transaction()
    # t.add_query(q.update, grades_table, 0, *[None, 1, None, 2, None])
    """
    def add_query(self, query, table, *args):
        self.queries.append((query, args))
        self.table = table

    # If you choose to implement this differently this method must still return True if transaction commits or False on abort
    def run(self):
        for query, args in self.queries:
            valid_rid, current_record = None, None
            if query.__name__ == 'insert':
                valid_rid = self.table.num_records
            if query.__name__ == 'update' or query.__name__ == 'delete':
                # Only need to roll back if the query type is update
                valid_rid = self.table.index.locate(0, args[0])[0]
                if valid_rid is None:
                    raise Exception(f"No element with this rid: {valid_rid} in the DB")
                current_record = self.table.read_record(valid_rid)
            # Execute query
            result = query(*args)
            if result == False:
                # If the query has failed the transaction should abort
                return self.abort(query, valid_rid, current_record)
        return self.commit()

    def abort(self, roll_back_op, roll_back_rid, roll_back_data=None):
        # Overwrite all the changes with previous data, only when the thread aborted
        if roll_back_op.__name__ == 'insert':
            log_file = open('./ECS165/log.txt', 'a')
            log_file.write(f"THREAD ABORTED: Command [ Insert rid: {roll_back_rid} ]. This could happen from system crashes or no-wait 2PL locking.\n")
        if roll_back_op.__name__ == 'update' or roll_back_op.__name__ == 'delete':
            log_file = open('./ECS165/log.txt', 'a')
            log_file.write(f"THREAD ABORTED: Command [ {roll_back_op.__name__.capitalize()} rid: {roll_back_rid} ]. This could happen from system crashes or no-wait 2PL locking.\n")
            self.table.update_record(roll_back_data, roll_back_rid)
        return False

    def commit(self):
        return True