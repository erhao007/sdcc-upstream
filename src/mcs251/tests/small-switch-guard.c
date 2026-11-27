/* Check that five dense cases use legal Source Mode EJMP vectors. */
unsigned char
mcs251_small_switch (unsigned char selector)
{
  switch (selector)
    {
    case 0: return 10;
    case 1: return 21;
    case 2: return 32;
    case 3: return 43;
    case 4: return 54;
    default: return 99;
    }
}
