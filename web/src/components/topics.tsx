import { useEffect, type MouseEvent, type ReactNode } from 'react';
import { Tabs } from '@binarygarden/flora/navigation';
import type { Topic } from '../../shared/files.ts';

/**
 * The day's topics. The address always names the topic and
 * story on screen, so it can be shared.
 *
 * A link inside with `data-topic` (and `data-story`) is followed here: it
 * switches the tab and scrolls to the story.
 */
export function Topics({
  topic,
  story,
  show,
  topics,
  busy,
}: {
  /** the topic on screen */
  topic: Topic;
  /** the number of the selected story */
  story?: string;
  show: (topic: Topic, story?: string) => void;
  topics: { id: Topic; label: string; stories: ReactNode }[];
  /** another day is loading; this one stays until it arrives */
  busy: boolean;
}) {
  // The selected story is marked and scrolled to, and unmarked when the
  // selection moves on.
  useEffect(() => {
    const selected = story && document.getElementById(`story-${story}`);
    if (!selected) return;
    selected.setAttribute('data-selected', '');
    selected.scrollIntoView();
    return () => selected.removeAttribute('data-selected');
  }, [topic, story]);

  const follow = (event: MouseEvent) => {
    const link = (event.target as Element).closest<HTMLElement>('[data-topic]');
    if (!link || event.metaKey || event.ctrlKey || event.shiftKey) return;
    event.preventDefault();
    const to = link.dataset;
    // The selected story again: unselect it.
    const again = to.topic === topic && to.story === story;
    show(to.topic as Topic, again ? undefined : to.story);
  };

  return (
    <div className="news-topics" aria-busy={busy} onClick={follow}>
      <Tabs
        value={topic}
        onChange={(value) => show(value as Topic)}
        items={topics.map(({ id, label, stories }) => ({
          value: id,
          label,
          content: stories,
        }))}
      />
    </div>
  );
}
