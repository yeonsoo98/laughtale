import { lazy, Suspense, type ComponentType, type LazyExoticComponent } from "react";
import { Navigate, useParams } from "react-router-dom";

/** /learn/:id → 개념 한 쪽. 파일은 pages/learn/<id>.tsx, 열 때 받음 */
const files = import.meta.glob<{ default: ComponentType }>("./learn/*.tsx");
const pages: Record<string, LazyExoticComponent<ComponentType>> = Object.fromEntries(
  Object.entries(files).map(([p, load]) => [p.slice("./learn/".length, -4), lazy(load)]),
);

export default function LearnTopic() {
  const { id = "" } = useParams();
  const Page = pages[id];
  if (!Page) return <Navigate to="/learn" replace />;
  return <Suspense fallback={<div className="skel" style={{ height: 560 }} role="status" aria-label="불러오는 중" />}><Page /></Suspense>;
}
