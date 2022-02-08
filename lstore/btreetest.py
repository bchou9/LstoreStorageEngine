from BTrees.OOBTree import OOBTree

btree = OOBTree()

btree.insert(1,[2])
btree.insert(2,[4])
btree.insert(3,[2])
btree.insert(4,[1])
btree.insert(5,[3])
val = btree.get(1)
val.append(123)


keys = btree.values(min=2, max=4)
vals = []
print(keys)
for k in keys:
    print(k[0])
    #vals.append(btree.get(k))

#print(vals)

#for k in btree.keys():
#    print(k)

#for v in btree.values():
#    print(v)
