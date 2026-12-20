// The marks on the ground while somebody is driven: they stay where they are, so that it is seen that the figure gets somewhere. At every
// metre lies a dot, and in place of every third a star or a heart. What is finer than a pixel grows fainter instead of flickering.

static const float kMarksApart = 1;         // metres. At a sprint it is a tenth of it from one picture to the next: much closer they would seem to stand
static const float kDot = 0.022;            // metres, from its middle to its edge
static const float kStar = 0.085;
static const float kMarksFadeFrom = 2.5, kMarksGoneAt = 9;  // metres from the figure

struct Mark
{
    float there;    // how much of a pixel it covers, and how strong it is so far off
    float star;     // 1 if it is a star or heart
};

Mark mark_at(float2 place, float from_middle, float2 pixel)
{
    float2 number = round(place / kMarksApart), at = place - number * kMarksApart;
    float2 third = abs(number / 3 - round(number / 3));
    float wide = max(pixel.x, pixel.y);
    Mark mark;
    mark.star = max(third.x, third.y) < 0.1;
    float size = mark.star ? kStar : kDot;
    bool heart = frac((number.x + number.y) / 6 + 0.25) > 0.5;
    float outside = !mark.star ? length(at) - kDot : (heart ? outside_heart(at / kStar) : outside_star(at / kStar)) * kStar;
    float seen = 1 - smoothstep(kMarksFadeFrom, kMarksGoneAt, from_middle);
    mark.there = marks * seen * covered(outside, wide) * saturate(2 * size / wide);
    return mark;
}
