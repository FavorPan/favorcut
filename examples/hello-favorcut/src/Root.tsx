import React from 'react';
import { Composition } from 'remotion';
import { HelloFavorCut, type HelloFavorCutProps } from './HelloFavorCut';
import timing from './timing.json';

export const RemotionRoot: React.FC = () => {
  const defaultProps: HelloFavorCutProps = {
    showSafeGuide: false,
  };

  return (
    <>
      <Composition
        id="HelloFavorCut-16x9"
        component={HelloFavorCut}
        durationInFrames={timing.totalFrames}
        fps={timing.fps}
        width={1920}
        height={1080}
        defaultProps={defaultProps}
      />
      <Composition
        id="HelloFavorCut-9x16"
        component={HelloFavorCut}
        durationInFrames={timing.totalFrames}
        fps={timing.fps}
        width={1080}
        height={1920}
        defaultProps={defaultProps}
      />
    </>
  );
};
