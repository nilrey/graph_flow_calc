# python 3.12.10
# установить pip install networkx
# для запуска возможно понадобится полный путь к файлу - pwd
# запуск: python  mpcd_pk_bandwidth_1.0.py 
# NB! в следующих версиях параметры запуска будут расширены
import networkx as nx
import matplotlib.pyplot as plt

# Создаем направленный граф
G = nx.DiGraph()
# Крайние точки 
start = 'S'
end = 'T'

# Добавляем ребра с их максимальной вместимостью (capacity)
G.add_edge('S', 'A', capacity=4)
G.add_edge('S', 'B', capacity=2)
G.add_edge('A', 'C', capacity=3)
G.add_edge('B', 'C', capacity=2)
G.add_edge('B', 'D', capacity=1)
G.add_edge('C', 'T', capacity=4)
G.add_edge('D', 'T', capacity=1)

# Вычисляем максимальный поток от 'S' (источник) к 'T' (сток)
flow_value, flow_dict = nx.maximum_flow(G, start, end, flow_func=nx.algorithms.flow.edmonds_karp)

# Вывод результата
print(f"Максимальный поток: {flow_value}")
print(f"Словарь потоков: {flow_dict}")
# for u in flow_dict:
#     for v in flow_dict[u]:
#         if flow_dict[u][v] > 0:
#             print(f"{u} -> {v} : {flow_dict[u][v]}")


# Визуализация графа

pos = nx.spring_layout(G)
# Фиксация координат узлов в абстрактной системе координат (не зависят от размера графика)
pos = {
    'S': (0, 0),
    'A': (1, 1),
    'B': (1, -1),
    'C': (2, 0.5),
    'D': (2, -0.5),
    'T': (5, 0)
}
plt.figure(figsize=(10, 10))

# Разный цвет для крайних точек
node_colors = []
for node in G.nodes():
    if node == start:
        node_colors.append('red')
    elif node == end:
        node_colors.append('green')
    else:
        node_colors.append('lightblue')

nx.draw_networkx_nodes(G, pos, node_color=node_colors)
nx.draw_networkx_labels(G, pos)
nx.draw_networkx_edges(G, pos )

flow_edge_labels = {}
for u in flow_dict:
    for v in flow_dict[u]:
        if flow_dict[u][v] > 0:
            flow_edge_labels[(u, v)] = f"{flow_dict[u][v]} / {G[u][v]['capacity']}"

nx.draw_networkx_edge_labels(G, pos, edge_labels=flow_edge_labels, font_size=10)

plt.title(f"Максимальный поток: {flow_value}")
plt.axis('off')
plt.show()