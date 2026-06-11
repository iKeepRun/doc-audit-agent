export function HeartbeatIndicator({ label = 'SSE 心跳 5s' }: { label?: string }) {
  return (
    <span className="heartbeat">
      <span className="heartbeat__pulse" />
      {label}
    </span>
  );
}
