/**
 * ModalRoot — 渲染当前激活的弹窗
 */
import { useModalState } from '@/lib/modalBus';
import { AcceptThreeStepModal } from './AcceptThreeStepModal';
import { EditDiffModal } from './EditDiffModal';
import { ReclassifyModal } from './ReclassifyModal';
import { CommentModal } from './CommentModal';
import { TraceModal } from './TraceModal';

export function ModalRoot() {
  const { key } = useModalState();
  if (!key) return null;
  return (
    <>
      {key === 'm06_accept' && <AcceptThreeStepModal />}
      {key === 'm07_edit' && <EditDiffModal />}
      {key === 'm08_reclassify' && <ReclassifyModal />}
      {key === 'm_comment' && <CommentModal />}
      {key === 'm_trace' && <TraceModal />}
    </>
  );
}
