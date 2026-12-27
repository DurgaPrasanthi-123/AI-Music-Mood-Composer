import { useState } from 'react';
import { Outlet } from 'react-router-dom';
import { useAudioPlayer } from '../../context/AudioPlayerContext';
import GlobalAudioPlayer from './GlobalAudioPlayer';
import Navbar from './Navbar';
import Sidebar from './Sidebar';

export default function AppShell() {
  const [sidebarOpen, setSidebarOpen] = useState(false);
  const { currentTrack } = useAudioPlayer();

  return (
    <div className="flex min-h-screen flex-col text-ink-primary transition-colors duration-200">
      <Navbar onMenuClick={() => setSidebarOpen((v) => !v)} />
      <div className="flex flex-1">
        <Sidebar open={sidebarOpen} onClose={() => setSidebarOpen(false)} />
        <main
          className={`flex-1 overflow-x-hidden px-4 py-6 sm:px-6 lg:px-8 ${
            currentTrack ? 'pb-44 sm:pb-32' : 'pb-10'
          }`}
        >
          <div className="mx-auto max-w-6xl">
            <Outlet />
          </div>
        </main>
      </div>
      <GlobalAudioPlayer />
    </div>
  );
}
