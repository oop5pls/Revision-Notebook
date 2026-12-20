# Discrete mathematics questions

Use the English [discrete_mathematics_terms.csv](../resources/discrete_mathematics_terms.csv) as the evaluation corpus. Send only the question to the app. Record the model and retrieval settings for each run, then paste each response into the **Given answer** column. Paraphrases count if they preserve the distinction in the expected answer.

## Direct lookups

| Question | Expected answer | Given answer |
| --- | --- | --- |
| 01. What is a multiset? | **Multiset.** An unordered collection that records the multiplicity of each element. | |
| 02. What is an ordinary generating function? | **Ordinary generating function.** A formal power series whose coefficient of x^n is the sequence term a_n. | |
| 03. What is a derangement? | **Derangement.** A permutation with no fixed points. | |
| 04. What is a homogeneous recurrence? | **Homogeneous recurrence.** A linear recurrence whose forcing term is identically zero. | |
| 05. What is an isolated vertex? | **Isolated vertex.** A vertex of degree zero with no incident edges. | |
| 06. What is a complete bipartite graph? | **Complete bipartite graph.** Every vertex in either part is joined to every vertex in the other, with no edges within either part. | |
| 07. What is a forest? | **Forest.** A graph with no cycles. Each connected component is a tree. | |
| 08. What is a minimum spanning tree? | **Minimum spanning tree.** A spanning tree with the smallest total edge weight among the spanning trees of a connected weighted graph. | |
| 09. What is the crossing number of a graph? | **Crossing number.** The fewest edge crossings away from shared endpoints across all drawings in the plane. | |
| 10. What is a Latin square? | **Latin square.** A square array in which each symbol occurs exactly once in each row and column. | |

## Distinguishing closely related terms

| Question | Expected answer | Given answer |
| --- | --- | --- |
| 11. Under the glossary's convention, what is a proper assignment of colors to vertices called when it uses exactly k distinct colors? | **k-coloring of vertices.** The assignment itself uses exactly k colors. | |
| 12. What do you call a graph if its vertices admit a proper coloring with k colors or fewer, even when fewer colors suffice? | **k-colorable graph.** It admits a proper vertex coloring using at most k colors. | |
| 13. What do you call a graph if a proper vertex coloring needs at least k colors and exactly k colors suffice? | **k-chromatic graph.** Its minimum number of colors is exactly k. | |
| 14. Which invariant gives the minimum palette size when every pair of adjacent vertices must receive different colors? | **Chromatic number.** The objects receiving colors are vertices. | |
| 15. Which invariant gives the minimum palette size when any two distinct edges sharing a vertex must receive different colors? | **Chromatic index.** The objects receiving colors are edges. | |
| 16. What do you call a plane map whose regions can be given at most k colors, with different colors required only when regions share a boundary edge? | **k-face-colorable map.** Faces sharing an edge must receive different colors. Faces sharing only a vertex may have the same color. | |
| 17. Which connectivity property holds if a directed graph becomes connected when its arrows are ignored, even though some ordered pair of vertices is unreachable when the arrows are followed? | **Weakly connected directed graph.** Reachability is tested in the underlying undirected graph. | |
| 18. Which connectivity property requires every vertex in a directed graph to reach every other vertex by following the arrows? | **Strongly connected directed graph.** A direction-respecting walk exists for every ordered pair of vertices. | |
| 19. What property does an undirected graph have if its edges can be assigned directions so that every vertex can then reach every other vertex? | **Strongly orientable graph.** The input is undirected and admits a strongly connected orientation. | |
| 20. What is the general term for a digraph that forbids loops and repeated arcs in the same direction but permits a pair of vertices to have arcs in both directions? | **Simple directed graph.** There is at most one arc per ordered pair of distinct vertices. | |
| 21. What kind of digraph is obtained by assigning a direction to each edge of a complete graph? | **Tournament.** Exactly one direction is present for every pair of distinct vertices. | |
| 22. What kind of tournament guarantees an arc from u to w whenever it has arcs from u to v and from v to w? | **Transitive tournament.** Its orientation is transitive, equivalently it has no directed cycles. | |
| 23. What is a vertex called if arrows can leave it but none enter it? | **Source vertex.** Its indegree is zero. | |
| 24. What is a vertex called if arrows can enter it but none leave it? | **Sink vertex.** Its outdegree is zero. | |
| 25. What do you call a walk that may revisit vertices but never traverses an edge a second time? | **Trail.** Edges are distinct, while vertices can repeat. | |
| 26. What do you call a trail with no repeated vertices, apart from the source's possible exception for its first and last vertex? | **Path.** Vertex repetition is forbidden except for the source's endpoint convention. | |
| 27. What is a closed route called if it traverses each edge exactly once and is allowed to visit a vertex more than once? | **Eulerian circuit.** The exact-once requirement applies to edges. | |
| 28. What is a cycle called if it visits every vertex exactly once before returning to the start, even if some edges are skipped? | **Hamiltonian cycle.** The exact-once requirement applies to vertices, apart from closing the cycle. | |
| 29. What do you call a set of edges whose removal increases the number of connected components, while removing any proper subset would fail to do so? | **Minimal edge cut.** The disconnecting set is minimal by inclusion. | |
| 30. Which subgraph keeps every original vertex and has one tree for each original connected component? | **Spanning forest.** It retains the original vertex set and preserves the component partition with acyclic edges. | |

## Missing or partially supported answers

These questions move from topics absent from the glossary to questions with closely related entries and finally to questions where the glossary supports only part of the answer.

| Question | Expected answer | Given answer |
| --- | --- | --- |
| 31. What is conjunctive normal form in propositional logic? | **Insufficient context.** The glossary gives no definition of conjunctive normal form. | |
| 32. In a directed acyclic graph, what order does a topological sort require for the endpoints of each arc? | **Insufficient context.** The glossary defines directed graphs and arcs but gives no topological ordering rule. | |
| 33. How does Bellman–Ford test for a reachable negative-weight cycle after its relaxation passes? | **Insufficient context.** The glossary describes shortest paths and Dijkstra's algorithm but gives no Bellman–Ford procedure. | |
| 34. Which two forbidden subdivisions appear in Kuratowski's characterization of planar graphs? | **Insufficient context.** The glossary covers planarity and subdivision through homeomorphic graphs but does not state Kuratowski's characterization. | |
| 35. What bounds does Vizing's theorem give for the chromatic index of a simple graph in terms of its maximum degree? | **Insufficient context.** Vertex degree and chromatic index are defined, but the theorem's bounds are absent. | |
| 36. What recurrence does the Held–Karp dynamic programming algorithm use to solve the traveling salesman problem? | **Insufficient context.** The glossary states the optimization problem but gives no Held–Karp recurrence. | |
| 37. What condition on bridges does Robbins's theorem give for a connected undirected graph to admit a strongly connected orientation? | **Insufficient context.** Bridges and strongly orientable graphs are both defined, but the characterization linking them is absent. | |
| 38. How did Hall originally word the problem in his paper, and what terms did he use for the objects being selected? | **Insufficient context.** The glossary gives Hall's condition and the matching formulation. It contains no primary-source wording. | |
| 39. A bipartite graph satisfies Hall's marriage condition. Does this guarantee a matching that covers its designated part, and which exact vertex pairs are matched? | **Partially supported.** Such a matching exists. The exact pairs cannot be determined without knowing the graph's vertices and edges. | |
| 40. What edge-weight restriction does the glossary give for Dijkstra's algorithm, and what rule does its implementation use to break ties between vertices with the same tentative distance? | **Partially supported.** The edge weights must be nonnegative. The glossary gives no implementation-specific tie-breaking rule. | |
