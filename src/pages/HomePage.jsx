import Header from '../components/Header.jsx';
import SiteFooter from '../components/SiteFooter.jsx';
import HomeEssentials from '../components/HomeEssentials.jsx';
import HomeHero from '../components/HomeHero.jsx';
import HomeCategories from '../components/HomeCategories.jsx';
import SectionRenderer from '../theme/SectionRenderer.jsx';
import { useTheme } from '../theme/ThemeContext.jsx';

/**
 * Accueil, dans cet ordre :
 * 1. la bannière : visuel Jodhur (ivoire, vert olive, papier déchiré) + textes de l'administration (1re diapositive
 *    d'Admin → Visuels marketing, sinon section « hero » du thème) (HomeHero) ;
 * 2. « Explorer par catégorie » (photos réelles des produits de chaque catégorie) ;
 * 3. la 1re section « produits » du thème (Produits du moment) ;
 * 4. « Nos collections » (onglets des collections qui ont des produits) ;
 * 5. les autres sections du thème, dans leur ordre.
 */
export default function HomePage() {
  const { theme, heroSlides } = useTheme();
  const visible = theme.home.filter((s) => !s.disabled);
  const useSlides = Array.isArray(heroSlides);
  const themeHero = !useSlides && visible[0]?.type === 'hero' ? [visible[0]] : [];
  const rest = visible.filter((s) => (useSlides ? s.type !== 'hero' : s !== themeHero[0]));
  const trending = rest.find((s) => s.type === 'product_collection');
  const others = rest.filter((s) => s !== trending);
  return (
    <>
      <Header />
      <main className="home">
        <HomeHero slide={useSlides ? heroSlides[0] || null : null} section={themeHero[0] || null} />
        <HomeCategories />
        {trending && <SectionRenderer sections={[trending]} />}
        <HomeEssentials />
        <SectionRenderer sections={others} />
      </main>
      <SiteFooter />
    </>
  );
}
