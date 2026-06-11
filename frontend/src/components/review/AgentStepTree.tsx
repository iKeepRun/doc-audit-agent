/**
 * AgentStepTree — LangSmith 风格状态树
 */
interface Node {
  name: string;
  status: 'success' | 'running' | 'failed' | 'pending';
  meta?: string;
  children?: Node[];
}

interface Props {
  nodes: Node[];
}

const ICON: Record<Node['status'], string> = {
  success: '✓', running: '↻', failed: '✕', pending: '○',
};

export function AgentStepTree({ nodes }: Props) {
  return (
    <div className="agent-tree">
      {nodes.map((n) => (
        <Node key={n.name} node={n} depth={0} />
      ))}
    </div>
  );
}

function Node({ node, depth }: { node: Node; depth: number }) {
  return (
    <>
      <div
        className={`agent-tree__node ${depth === 0 ? 'agent-tree__node--root' : ''}`}
        style={depth > 0 ? { opacity: node.status === 'pending' ? 0.5 : 1 } : undefined}
      >
        <span className={`agent-tree__icon agent-tree__icon--${node.status}`}>
          {ICON[node.status]}
        </span>
        <span className="agent-tree__name">{node.name}</span>
        {node.meta && <span className="agent-tree__meta">{node.meta}</span>}
      </div>
      {node.children?.map((c) => <Node key={c.name} node={c} depth={depth + 1} />)}
    </>
  );
}
