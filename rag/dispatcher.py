"""Tool dispatchers for agent and graph-agent modes.

Dict-based dispatch replaces the if-elif chain. Each tool maps to a lambda
that extracts the right args and calls the corresponding AgentTools method.
"""


def dispatch_tool(tool_name: str, args: dict, tools) -> dict:
    """Execute a standard agent tool call and return the result."""
    DISPATCH = {
        'get_table_columns': lambda: tools.get_table_columns(
            args['table_name'],
            like=args.get('like'),
            only_keys=args.get('only_keys', False),
            compact=args.get('compact', False),
        ),
        'get_table_description': lambda: tools.get_table_description(args['table_name']),
        'get_foreign_keys': lambda: tools.get_foreign_keys(args['table_name']),
        'find_join_path': lambda: tools.find_join_path(args['table_a'], args['table_b']),
        'get_column_details': lambda: tools.get_column_details(args['table_name'], args['column_name']),
        'list_all_tables': lambda: tools.list_all_tables(),
        'search_schema': lambda: tools.search_schema(
            args['question'],
            top_k=args.get('top_k', 15),
            table=args.get('table'),
            only_keys=args.get('only_keys', False),
            min_score=args.get('min_score'),
            types=args.get('types'),
        ),
        'search_columns': lambda: tools.search_schema(  # backward-compatible alias
            args['question'],
            top_k=args.get('top_k', 15),
            table=args.get('table'),
            only_keys=args.get('only_keys', False),
            min_score=args.get('min_score'),
            types=args.get('types'),
        ),
        'search_tables_by_topic': lambda: tools.search_tables_by_topic(args['topic']),
        'get_metric_definition': lambda: tools.get_metric_definition(args['metric_name']),
        'search_columns_by_value': lambda: tools.search_columns_by_value(args['value']),
        'find_tables_with_column': lambda: tools.find_tables_with_column(args['column_name']),
        'get_common_columns': lambda: tools.get_common_columns(args['table_a'], args['table_b']),
        'check_join_validity': lambda: tools.check_join_validity(
            args['table_a'], args['column_a'],
            args['table_b'], args['column_b'],
        ),
        'get_sample_rows': lambda: tools.get_sample_rows(args['table_name'], args.get('limit', 3)),
        'validate_sql': lambda: tools.validate_sql(args['sql']),
        'execute_sql': lambda: tools.execute_sql(args['sql']),
        'get_distinct_values': lambda: tools.get_distinct_values(
            args['table_name'], args['column_name'], args.get('limit', 25)),
        'explore': lambda: tools.explore(args['entity']),
        'traverse': lambda: tools.traverse(args['table'], follow=args.get('follow')),
        'suggest_query_plan': lambda: tools.suggest_query_plan(args['question'], top_k=args.get('top_k', 12)),
        'list_all_metrics': lambda: tools.list_all_metrics(),
        'semantic_relationship_search': lambda: tools.semantic_relationship_search(
            args['query'],
            top_k=args.get('top_k', 10),
            min_score=args.get('min_score'),
        ),
        'k_hop_subgraph': lambda: tools.k_hop_subgraph(
            args['start_table'],
            k=args.get('k', 2),
            edge_labels=args.get('edge_labels'),
        ),
    }
    fn = DISPATCH.get(tool_name)
    if fn is None:
        return {'error': f'Unknown tool: {tool_name}'}
    return fn()


def dispatch_graph_tool(tool_name: str, args: dict, tools) -> dict:
    """Execute a graph-agent tool call (4 tools only)."""
    DISPATCH = {
        'explore': lambda: tools.explore(args['entity']),
        'search': lambda: tools.search_schema(args['query'], top_k=args.get('top_k', 10)),
        'validate_sql': lambda: tools.validate_sql(args['sql']),
        'execute_sql': lambda: tools.execute_sql(args['sql']),
    }
    fn = DISPATCH.get(tool_name)
    if fn is None:
        return {'error': f'Unknown tool: {tool_name}'}
    return fn()
