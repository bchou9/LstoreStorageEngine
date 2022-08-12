from BTrees.IOBTree import IOBTree

btree = IOBTree()

btree.insert(1,[2])
btree.insert(2,[4])
btree.insert(3,[2])
btree.insert(4,[1])
btree.insert(5,[3])
val = btree.get(1)
val.append(123)


#keys = btree.values(min=2, max=4)
keys = btree.keys()
vals = []
for k in keys:
    print(k)
    #vals.append(btree.get(k))

#values = btree.get(1)
values = btree.values()
for v in values:
    print(v)

#print(btree.pop(1))
btree.__delitem__(2)

for k in keys:
    print(k)

for v in values:
    print(v)

#print(btree.__len__())

#print(vals)

#for k in btree.keys():
#    print(k)

#for v in btree.values():
#    print(v)
