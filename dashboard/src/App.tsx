import { Link, NavLink, Route, Routes } from "react-router";
import { ClaimPage } from "./ClaimPage";
import { InstructionsPage } from "./InstructionsPage";
import { CLAIM_PAGE, INSTRUCTIONS_PAGE, QUEUE_PAGE } from "./paths";
import { QueuePage } from "./QueuePage";

export function App() {
  return (
    <>
      <header className="site">
        <Link to={QUEUE_PAGE} className="brand">
          UnderCover
        </Link>
        <span className="tagline">Claims desk</span>
        <nav aria-label="Main">
          <NavLink to={QUEUE_PAGE} end>
            Queue
          </NavLink>
          <NavLink to={INSTRUCTIONS_PAGE}>Instructions</NavLink>
        </nav>
      </header>
      <main>
        <Routes>
          <Route path={QUEUE_PAGE} element={<QueuePage />} />
          <Route path={CLAIM_PAGE} element={<ClaimPage />} />
          <Route path={INSTRUCTIONS_PAGE} element={<InstructionsPage />} />
          <Route path="*" element={<p>There is no page here.</p>} />
        </Routes>
      </main>
    </>
  );
}
