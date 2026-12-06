import { createContext, useContext } from 'react';

export const AudioState = createContext(null);

export function useAudio() {
  return useContext(AudioState);
}
