import subprocess
T={"users":"user_id PK|email UQ|password_hash|full_name|role|is_active",
"customers":"customer_id PK|user_id FK,UQ|full_name|phone|address",
"publishers":"publisher_id PK|name UQ","categories":"category_id PK|name UQ","authors":"author_id PK|name UQ",
"books":"book_id PK|isbn UQ|title|publisher_id FK|category_id FK|price|stock_qty|reorder_level|is_active",
"book_authors":"book_id PK,FK|author_id PK,FK",
"orders":"order_id PK|customer_id FK|created_by FK|status|created_at",
"order_items":"order_id PK,FK|book_id PK,FK|quantity|unit_price",
"invoices":"invoice_id PK|order_id FK,UQ|issued_at",
"payments":"payment_id PK|invoice_id FK|amount|method|received_by FK|paid_at",
"stock_movements":"movement_id PK|book_id FK|change|reason|order_id FK|user_id FK|moved_at"}
R=[("users","customers","0..1","0..1"),("publishers","books","1","N"),("categories","books","1","N"),("books","book_authors","1","N"),("authors","book_authors","1","N"),
("customers","orders","1","N"),("users","orders","1","N"),("orders","order_items","1","N"),("books","order_items","1","N"),("orders","invoices","1","0..1"),
("invoices","payments","1","N"),("users","payments","1","N"),("books","stock_movements","1","N"),("users","stock_movements","1","N"),("orders","stock_movements","0..1","N")]
d='digraph G{rankdir=LR;nodesep=0.4;ranksep=1.0;node[shape=plain,fontname=Helvetica];edge[dir=none,fontname=Helvetica,fontsize=10,color="#555555"];\n'
for t,c in T.items():
    rows="".join(f'<TR><TD ALIGN="LEFT">{x}</TD></TR>' for x in c.split("|"))
    d+=f'{t}[label=<<TABLE BORDER="0" CELLBORDER="1" CELLSPACING="0"><TR><TD BGCOLOR="#cfe0f0"><B>{t}</B></TD></TR>{rows}</TABLE>>];\n'
for a,b,x,y in R: d+=f'{a}->{b}[taillabel="{x}",headlabel="{y}"];\n'
subprocess.run(["dot","-Tpng","-Gdpi=130","-o","docs/er_diagram.png"],input=(d+"}").encode(),check=True)
