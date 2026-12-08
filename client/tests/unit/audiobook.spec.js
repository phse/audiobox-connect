import each from 'jest-each';
import Library from '@/components/Library.vue';

describe('audiobook ordering within a collection', () => {
  each([
    [
      { episode_number: 1, title: 'Bob hilft dem Weihnachtsmann' },
      { episode_number: 2, title: 'Spass im Schnee' },
      -1,
    ],
    [
      { episode_number: 3, title: 'Bob hilft dem Weihnachtsmann' },
      { episode_number: 1, title: 'Will nicht baden' },
      2,
    ],
    [
      { episode_number: null, title: 'Bob hilft dem Weihnachtsmann' },
      { episode_number: 1, title: 'Bob hilft dem Weihnachtsmann' },
      1,
    ],
    [
      { episode_number: null, title: 'Bob' },
      { episode_number: null, title: 'Alice' },
      1,
    ],
  ]).it("when the input is '%s' and '%s'", (lhs, rhs, expected) => {
    const cmp = Library.methods.byEpisodeThenTitle(lhs, rhs);
    expect(cmp).toEqual(expected);
  });
});
