// XiaoGu Studio — modified from OpenDirector v0.1.10 (Apache-2.0).
import { lazy, Suspense } from "react";
import "./styles/base.css";
import "./features/care/xiaogu-tokens.css";
import { IconSprite } from "./features/care/SvgIcon";
import { useT } from "./i18n/I18nProvider";

const CanvasWorkspace = lazy(() => import("./features/canvas/CanvasWorkspace"));

function LoadingScreen() {
  const t = useT();
  return (
    <div className="canvas-loading-screen" role="status">
      <span className="canvas-loading-message"><span className="canvas-loading-spinner" aria-hidden="true" />{t("app.loading")}</span>
    </div>
  );
}

export default function App() {
  return (
    <>
      <IconSprite />
      <Suspense fallback={<LoadingScreen />}>
        <CanvasWorkspace />
      </Suspense>
    </>
  );
}
