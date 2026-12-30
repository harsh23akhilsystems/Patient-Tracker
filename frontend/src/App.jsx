import { Navigate, Route, Routes, useLocation } from 'react-router-dom';
import { homeFor, useAuth } from './auth/AuthContext.jsx';
import ArrivalsPage from './pages/ArrivalsPage.jsx';
import LoginPage from './pages/LoginPage.jsx';
import PatientPage from './pages/PatientPage.jsx';
import VisitPage from './pages/VisitPage.jsx';

function Protected({ role, children }) {
  const { user } = useAuth();
  const { pathname } = useLocation();
  if (!user) return <Navigate to="/login" replace state={{ from: pathname }} />;
  if (user.role !== role) return <Navigate to={homeFor(user)} replace />;
  return children;
}

export default function App() {
  const { user } = useAuth();
  return (
    <Routes>
      <Route path="/login" element={<LoginPage />} />
      <Route path="/track" element={<VisitPage />} />
      <Route path="/patient" element={<Protected role="patient"><PatientPage /></Protected>} />
      <Route path="/doctor" element={<Protected role="doctor"><ArrivalsPage role="doctor" /></Protected>} />
      <Route path="/staff" element={<Protected role="staff"><ArrivalsPage role="staff" /></Protected>} />
      <Route path="*" element={<Navigate to={user ? homeFor(user) : '/login'} replace />} />
    </Routes>
  );
}
