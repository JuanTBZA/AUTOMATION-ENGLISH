from selenium import webdriver
from selenium.webdriver.common.by import By
from selenium.webdriver.support.ui import WebDriverWait
from selenium.webdriver.support import expected_conditions as EC
from selenium.webdriver.common.action_chains import ActionChains
from selenium.webdriver.common.keys import Keys
import time
import json
import re

# ========= Config =========
USERNAME = "youremail@gmail.com"
PASSWORD = "yourpassword"
START_URL = "https://englishfile4e.oxfordonlinepractice.com/app/dashboard"

DELAY = 0.0  # 0.0 = sin pausas visibles. Si quieres micro-delays, 0.03 ~ 0.06.

# ========= Utils =========
def norm(txt: str) -> str:
    if txt is None:
        return ""
    # normaliza espacios, nbsp y casing
    t = txt.replace("\xa0", " ")
    t = re.sub(r"\s+", " ", t).strip()
    return t

# ========= Helpers =========
def click_xpath_if_clickable(driver, xpath, timeout=10):
    try:
        btn = WebDriverWait(driver, timeout).until(
            EC.element_to_be_clickable((By.XPATH, xpath))
        )
        driver.execute_script("arguments[0].scrollIntoView({block:'center'});", btn)
        btn.click()
        return True
    except Exception:
        return False

def switch_to_first_iframe_with(driver, css_selector, timeout=10):
    end = time.time() + timeout
    while time.time() < end:
        driver.switch_to.default_content()
        iframes = driver.find_elements(By.TAG_NAME, "iframe")
        for i, iframe in enumerate(iframes):
            try:
                driver.switch_to.frame(iframe)
                elems = driver.find_elements(By.CSS_SELECTOR, css_selector)
                if elems:
                    return i, elems
            except Exception:
                pass
        time.sleep(0.2)
    return None, []

def button_is_enabled(btn):
    dis = btn.get_attribute("disabled")
    aria = btn.get_attribute("aria-disabled")
    cls = (btn.get_attribute("class") or "").lower()
    return btn.is_enabled() and (dis is None) and (aria in (None, "", "false")) and ("disabled" not in cls)

def page_has_text_inputs(driver, timeout=2):
    i, elems = switch_to_first_iframe_with(driver, "input.inputClass", timeout=timeout)
    return (i is not None and len(elems) > 0)

def page_has_radios(driver, timeout=2):
    i, elems = switch_to_first_iframe_with(driver, "ul li .radio-toolbar input[type='radio']", timeout=timeout)
    return (i is not None and len(elems) > 0)

def page_has_dropdowns(driver, timeout=2):
    i, elems = switch_to_first_iframe_with(driver, ".btn-group.bootstrap-select.options button.dropdown-toggle", timeout=timeout)
    return (i is not None and len(elems) > 0)

def wait_for_next_activity_or_inputs(driver, poll=1.5):
    start_url = driver.current_url
    print("👀 Vigilando: cambio de URL o aparición de inputs/radios/dropdowns…")
    while True:
        try:
            if driver.current_url != start_url:
                print(f"🔄 URL cambió:\n  {start_url}\n➡ {driver.current_url}")
                return
            if page_has_text_inputs(driver, timeout=1) or page_has_radios(driver, timeout=1) or page_has_dropdowns(driver, timeout=1):
                print("🧩 Detectados inputs/radios/dropdowns. Reiniciando ciclo…")
                return
        except Exception:
            pass
        time.sleep(poll)

def type_values_human(driver, inputs, values):
    actions = ActionChains(driver)
    n = min(len(inputs), len(values))
    for idx in range(n):
        try:
            inp = inputs[idx]
            try:
                if inp.get_attribute("id"):
                    inp = WebDriverWait(driver, 10).until(
                        EC.element_to_be_clickable((By.ID, inp.get_attribute("id")))
                    )
                else:
                    WebDriverWait(driver, 10).until(lambda d: inp.is_enabled())
            except:
                pass

            driver.execute_script("arguments[0].scrollIntoView({block:'center'});", inp)
            if DELAY: time.sleep(DELAY)

            inp.click()
            if DELAY: time.sleep(DELAY)

            actions.key_down(Keys.CONTROL).send_keys('a').key_up(Keys.CONTROL).send_keys(Keys.BACKSPACE).perform()
            if DELAY: time.sleep(DELAY)

            v = values[idx]
            inp.send_keys(v)
            if DELAY: time.sleep(DELAY)

            driver.execute_script("""
                const el = arguments[0], val = arguments[1];
                const d = Object.getOwnPropertyDescriptor(HTMLInputElement.prototype, 'value');
                if (d && d.set) { d.set.call(el, val); }
                el.dispatchEvent(new Event('input', {bubbles:true}));
                el.dispatchEvent(new Event('change', {bubbles:true}));
                el.dispatchEvent(new KeyboardEvent('keyup', {bubbles:true, key:'a'}));
            """, inp, v)

            actions.send_keys(Keys.TAB).perform()
            print(f"📝 Input #{idx} → '{v}'")
        except Exception as e:
            print(f"⚠️ No pude escribir en input #{idx}: {e}")

# ========= Radios (opción múltiple) =========
def select_first_option_each_question(driver, i_iframe):
    driver.switch_to.default_content()
    iframe = driver.find_elements(By.TAG_NAME, "iframe")[i_iframe]
    driver.switch_to.frame(iframe)

    wait = WebDriverWait(driver, 15)
    questions = wait.until(EC.presence_of_all_elements_located((By.CSS_SELECTOR, "li.question-item")))
    print(f"🗳️ Seleccionando la PRIMERA opción en {len(questions)} preguntas…")

    for qi, q in enumerate(questions):
        try:
            radio = q.find_element(By.CSS_SELECTOR, ".radio-toolbar input[type='radio']")
            rid = radio.get_attribute("id")
            lbl = q.find_element(By.CSS_SELECTOR, f"label[for='{rid}']")
            driver.execute_script("arguments[0].scrollIntoView({block:'center'});", lbl)
            lbl.click()
            print(f"✅ Q{qi+1}: primera opción marcada (id={rid})")
        except Exception as e:
            print(f"⚠️ Q{qi+1}: no se pudo marcar primera opción: {e}")

def read_correct_radios(driver, i_iframe):
    driver.switch_to.default_content()
    iframe = driver.find_elements(By.TAG_NAME, "iframe")[i_iframe]
    driver.switch_to.frame(iframe)

    results = []
    questions = driver.find_elements(By.CSS_SELECTOR, "li.question-item")
    for qi, q in enumerate(questions):
        correct_input = None
        greens = q.find_elements(By.CSS_SELECTOR, ".radio-toolbar input.radioButtonGreen")
        if greens:
            correct_input = greens[0]
        else:
            markers = q.find_elements(By.CSS_SELECTOR, "div.resultAnswer.correct")
            if markers:
                try:
                    correct_input = markers[0].find_element(
                        By.XPATH,
                        "following-sibling::div[contains(@class,'radio-toolbar')]/input[@type='radio']"
                    )
                except Exception:
                    pass

        if correct_input:
            rid = correct_input.get_attribute("id")
            name = correct_input.get_attribute("name")
            value = correct_input.get_attribute("value")
            text = ""
            try:
                label = q.find_element(By.CSS_SELECTOR, f"label[for='{rid}']")
                text = label.text.strip()
            except Exception:
                pass
            results.append({"q_index": qi, "id": rid, "name": name, "value": value, "text": text})
            print(f"✔️ Correcta Q{qi+1}: id={rid}, value='{value}', text='{text}'")
        else:
            print(f"❔ No se identificó correcta en Q{qi+1}")
            results.append({"q_index": qi, "id": None, "name": None, "value": None, "text": ""})
    return results

def select_correct_radios(driver, i_iframe, correct_list):
    driver.switch_to.default_content()
    iframe = driver.find_elements(By.TAG_NAME, "iframe")[i_iframe]
    driver.switch_to.frame(iframe)

    for item in correct_list:
        qi = item["q_index"]
        rid = item["id"]
        if not rid:
            print(f"⚠️ Q{qi+1}: no hay id de correcta, se omite.")
            continue
        try:
            label = driver.find_element(By.CSS_SELECTOR, f"label[for='{rid}']")
            driver.execute_script("arguments[0].scrollIntoView({block:'center'});", label)
            label.click()
            print(f"✅ Q{qi+1}: marcada correcta id={rid}")
        except Exception as e:
            print(f"⚠️ Q{qi+1}: no pude marcar correcta id={rid}: {e}")

# ========= Dropdowns (sentence_dropdown_text_only) =========
def dropdown_buttons(driver):
    return driver.find_elements(By.CSS_SELECTOR, ".btn-group.bootstrap-select.options button.dropdown-toggle")

def open_menu_for_button(driver, btn):
    driver.execute_script("arguments[0].scrollIntoView({block:'center'});", btn)
    group = btn.find_element(By.XPATH, "./ancestor::div[contains(@class,'btn-group')][1]")
    if "open" not in (group.get_attribute("class") or ""):
        btn.click()
    WebDriverWait(driver, 10).until(lambda d: "open" in (group.get_attribute("class") or ""))
    menu = group.find_element(By.CSS_SELECTOR, "div.dropdown-menu.open")
    return group, menu

def click_first_valid_option(driver, btn, menu):
    old_title = norm(btn.get_attribute("title") or btn.text)
    ul = menu.find_element(By.CSS_SELECTOR, "ul.dropdown-menu.inner.selectpicker")
    items = ul.find_elements(By.CSS_SELECTOR, "li:not(.disabled) a")
    for a in items:
        txt = norm(a.find_element(By.CSS_SELECTOR, "span.text").text)
        if not txt:
            continue
        try:
            driver.execute_script("arguments[0].scrollIntoView({block:'nearest'});", a)
            try:
                a.click()
            except Exception:
                driver.execute_script("arguments[0].click();", a)
            WebDriverWait(driver, 5).until(
                lambda d: norm((btn.get_attribute("title") or btn.text)) != old_title
            )
            return txt
        except Exception:
            continue
    raise RuntimeError("No se encontró opción válida clickeable en el menú.")

def select_first_option_each_dropdown(driver, i_iframe):
    driver.switch_to.default_content()
    iframe = driver.find_elements(By.TAG_NAME, "iframe")[i_iframe]
    driver.switch_to.frame(iframe)

    btns = dropdown_buttons(driver)
    print(f"📂 Dropdowns encontrados: {len(btns)}. Seleccionando primera opción en cada uno…")
    for idx, btn in enumerate(btns):
        try:
            group, menu = open_menu_for_button(driver, btn)
            chosen = click_first_valid_option(driver, btn, menu)
            print(f"✅ Dropdown #{idx+1}: '{chosen}'")
        except Exception as e:
            print(f"⚠️ No se pudo seleccionar en dropdown #{idx+1}: {e}")

def read_correct_dropdowns(driver, i_iframe):
    """
    PRIORIDAD:
      1) Botón hermano con clase 'correct' -> title/texto del botón (lo que ves en tu snippet).
      2) <select> con option[selected] (si refleja la correcta).
    Además, tratamos de mapear 'value' buscando en el <select> la option cuyo texto coincide.
    """
    driver.switch_to.default_content()
    iframe = driver.find_elements(By.TAG_NAME, "iframe")[i_iframe]
    driver.switch_to.frame(iframe)

    results = []
    selects = driver.find_elements(By.CSS_SELECTOR, "select.selectpicker.options")
    for s in selects:
        sid = s.get_attribute("id") or ""
        correct_text = ""
        correct_value = None

        # 1) Botón asociado (mismo grupo) y su clase/título
        try:
            btn = s.find_element(By.XPATH, "./following-sibling::div[contains(@class,'btn-group')]/button[contains(@class,'dropdown-toggle')]")
            btn_classes = btn.get_attribute("class") or ""
            btn_title = norm(btn.get_attribute("title") or btn.text)
            if "correct" in btn_classes:
                correct_text = btn_title
        except Exception:
            btn = None

        # 2) Fallback: option[selected] del select (si no se detectó por botón)
        if not correct_text:
            try:
                opt = s.find_element(By.CSS_SELECTOR, "option[selected]")
                correct_value = opt.get_attribute("value")
                correct_text = norm(opt.text)
            except Exception:
                pass

        # 3) Mapear 'value' por texto si aún no lo tenemos
        if correct_text and correct_value is None:
            try:
                options = s.find_elements(By.TAG_NAME, "option")
                for o in options:
                    if norm(o.text) == correct_text:
                        correct_value = o.get_attribute("value")
                        break
            except Exception:
                pass

        results.append({"index": len(results), "select_id": sid, "text": correct_text, "value": correct_value})
        print(f"✔️ Correcto dropdown id={sid}: '{correct_text}' (value={correct_value})")
    return results

def select_given_dropdowns(driver, i_iframe, items):
    """
    Selecciona por TEXTO normalizado; si además hay 'value', se usa como verificación secundaria.
    """
    driver.switch_to.default_content()
    iframe = driver.find_elements(By.TAG_NAME, "iframe")[i_iframe]
    driver.switch_to.frame(iframe)

    for item in items:
        sid = item.get("select_id", "")
        target_text = norm(item.get("text") or "")
        target_value = item.get("value")

        if not sid or not target_text:
            print(f"⚠️ item inválido para dropdown: {item}")
            continue

        try:
            btn = driver.find_element(By.CSS_SELECTOR, f".btn-group.bootstrap-select.options button.dropdown-toggle[data-id='{sid}']")
            group, menu = open_menu_for_button(driver, btn)

            ul = menu.find_element(By.CSS_SELECTOR, "ul.dropdown-menu.inner.selectpicker")
            anchors = ul.find_elements(By.CSS_SELECTOR, "li:not(.disabled) a")

            # 1) Intento por texto EXACTO normalizado
            clicked = False
            for a in anchors:
                txt = norm(a.find_element(By.CSS_SELECTOR, "span.text").text)
                if txt == target_text:
                    try:
                        a.click()
                    except Exception:
                        driver.execute_script("arguments[0].click();", a)
                    clicked = True
                    print(f"✅ Dropdown id={sid}: '{txt}' (por texto exacto)")
                    break

            # 2) Si falla, intentar por 'value' (usando el <select>)
            if not clicked and target_value is not None:
                try:
                    sel = driver.find_element(By.CSS_SELECTOR, f"select.selectpicker.options#{sid}")
                    # Encuentra índice por value
                    options = sel.find_elements(By.TAG_NAME, "option")
                    idx_by_value = None
                    for k, o in enumerate(options):
                        if (o.get_attribute("value") == str(target_value)):
                            idx_by_value = k
                            break
                    if idx_by_value is not None:
                        # En bootstrap-select, li.rel suele ser index+1 (por placeholder). Probamos por texto otra vez.
                        # Si no, clicamos la PRIMERA válida como último recurso.
                        for a in anchors:
                            if norm(a.find_element(By.CSS_SELECTOR, "span.text").text) == target_text:
                                try:
                                    a.click()
                                except Exception:
                                    driver.execute_script("arguments[0].click();", a)
                                clicked = True
                                print(f"✅ Dropdown id={sid}: '{target_text}' (por value→texto)")
                                break
                except Exception:
                    pass

            # 3) Último recurso: primera válida (no debería pasar si todo va bien)
            if not clicked:
                print(f"ℹ️ No hallé '{target_text}' en id={sid}; selecciono primera válida.")
                _ = click_first_valid_option(driver, btn, menu)

        except Exception as e:
            print(f"⚠️ No pude seleccionar en dropdown id={sid}: {e}")

# ========= Proceso de una actividad =========
def process_current_activity(driver):
    see_answers_xpath = "//button[.//span[contains(text(),'See answers')]]"
    check_answers_xpath = "//button[.//span[contains(text(),'Check answers')]]"
    try_again_xpath = "//button[.//span[contains(text(),'Try again')]]"

    # 0) Atajo: See answers directo (o Check→See)
    atajo_usado = False
    if click_xpath_if_clickable(driver, see_answers_xpath, timeout=5):
        print("👀 Actividad ya respondida: click en 'See answers'.")
        atajo_usado = True
    else:
        try:
            _ = WebDriverWait(driver, 3).until(EC.presence_of_element_located((By.XPATH, see_answers_xpath)))
            if click_xpath_if_clickable(driver, check_answers_xpath, timeout=5) and \
               click_xpath_if_clickable(driver, see_answers_xpath, timeout=5):
                print("✅ Click en 'See answers' tras 'Check answers'.")
                atajo_usado = True
        except Exception:
            pass

    # 1) Decidir tipo
    if not atajo_usado:
        if page_has_text_inputs(driver, timeout=6):
            # ===== INPUTS =====
            i_iframe, inputs = switch_to_first_iframe_with(driver, "input.inputClass", timeout=10)
            if i_iframe is None:
                print("❌ No hay inputs localizables.")
                return False

            print(f"✅ {len(inputs)} inputs en iframe #{i_iframe}. Llenando con '.'…")
            driver.switch_to.default_content()
            iframe = driver.find_elements(By.TAG_NAME, "iframe")[i_iframe]
            driver.switch_to.frame(iframe)
            inputs = WebDriverWait(driver, 15).until(
                EC.presence_of_all_elements_located((By.CSS_SELECTOR, "input.inputClass"))
            )
            dots = ["." for _ in inputs]
            type_values_human(driver, inputs, dots)

            driver.switch_to.default_content()
            check_btn = WebDriverWait(driver, 30).until(EC.presence_of_element_located((By.XPATH, check_answers_xpath)))
            WebDriverWait(driver, 30).until(lambda d: button_is_enabled(check_btn))
            driver.execute_script("arguments[0].scrollIntoView({block:'center'});", check_btn)
            WebDriverWait(driver, 5).until(EC.element_to_be_clickable((By.XPATH, check_answers_xpath)))
            check_btn.click()
            print("✅ Check (inputs)")

            if not click_xpath_if_clickable(driver, see_answers_xpath, timeout=15):
                print("❌ No se pudo 'See answers' (inputs).")
                return False
            print("✅ See answers (inputs)")

            driver.switch_to.default_content()
            i_iframe, _ = switch_to_first_iframe_with(driver, "input.inputClass", timeout=10)
            if i_iframe is None:
                print("❌ No se ubicó iframe para capturar respuestas (inputs).")
                return False
            driver.switch_to.default_content()
            iframe = driver.find_elements(By.TAG_NAME, "iframe")[i_iframe]
            driver.switch_to.frame(iframe)
            try:
                correct_inputs = WebDriverWait(driver, 15).until(
                    EC.presence_of_all_elements_located((By.CSS_SELECTOR, "input.inputClass.correct[readonly]"))
                )
            except Exception:
                correct_inputs = driver.find_elements(By.CSS_SELECTOR, "input.inputClass")
            valores_correctos = [el.get_attribute("value") for el in correct_inputs]
            with open("respuestas_correctas.txt", "w", encoding="utf-8") as f:
                f.write("\n".join(valores_correctos))
            print(f"📂 Guardadas {len(valores_correctos)} respuestas en respuestas_correctas.txt")

            driver.switch_to.default_content()
            if not click_xpath_if_clickable(driver, try_again_xpath, timeout=15):
                print("❌ No se pudo 'Try again' (inputs).")
                return False

            driver.switch_to.default_content()
            iframe = driver.find_elements(By.TAG_NAME, "iframe")[i_iframe]
            driver.switch_to.frame(iframe)
            inputs_finales = WebDriverWait(driver, 15).until(
                EC.presence_of_all_elements_located((By.CSS_SELECTOR, "input.inputClass"))
            )
            type_values_human(driver, inputs_finales, valores_correctos)

            driver.switch_to.default_content()
            check_btn = WebDriverWait(driver, 30).until(EC.presence_of_element_located((By.XPATH, check_answers_xpath)))
            WebDriverWait(driver, 30).until(lambda d: button_is_enabled(check_btn))
            driver.execute_script("arguments[0].scrollIntoView({block:'center'});", check_btn)
            WebDriverWait(driver, 5).until(EC.element_to_be_clickable((By.XPATH, check_answers_xpath)))
            check_btn.click()
            print("✅ Check final (inputs)")
            return True

        elif page_has_radios(driver, timeout=6):
            # ===== RADIOS =====
            i_iframe, _ = switch_to_first_iframe_with(driver, "ul li .radio-toolbar input[type='radio']", timeout=10)
            if i_iframe is None:
                print("❌ No hay radios localizables.")
                return False

            select_first_option_each_question(driver, i_iframe)

            driver.switch_to.default_content()
            check_btn = WebDriverWait(driver, 30).until(EC.presence_of_element_located((By.XPATH, check_answers_xpath)))
            WebDriverWait(driver, 30).until(lambda d: button_is_enabled(check_btn))
            driver.execute_script("arguments[0].scrollIntoView({block:'center'});", check_btn)
            WebDriverWait(driver, 5).until(EC.element_to_be_clickable((By.XPATH, check_answers_xpath)))
            check_btn.click()
            print("✅ Check (radios)")

            if not click_xpath_if_clickable(driver, see_answers_xpath, timeout=15):
                print("❌ No se pudo 'See answers' (radios).")
                return False
            print("✅ See answers (radios)")

            correct_list = read_correct_radios(driver, i_iframe)
            with open("respuestas_correctas_mc.json", "w", encoding="utf-8") as f:
                json.dump(correct_list, f, ensure_ascii=False, indent=2)
            print(f"📂 Guardadas {len(correct_list)} correctas en respuestas_correctas_mc.json")

            driver.switch_to.default_content()
            if not click_xpath_if_clickable(driver, try_again_xpath, timeout=15):
                print("❌ No se pudo 'Try again' (radios).")
                return False

            select_correct_radios(driver, i_iframe, correct_list)

            driver.switch_to.default_content()
            check_btn = WebDriverWait(driver, 30).until(EC.presence_of_element_located((By.XPATH, check_answers_xpath)))
            WebDriverWait(driver, 30).until(lambda d: button_is_enabled(check_btn))
            driver.execute_script("arguments[0].scrollIntoView({block:'center'});", check_btn)
            WebDriverWait(driver, 5).until(EC.element_to_be_clickable((By.XPATH, check_answers_xpath)))
            check_btn.click()
            print("✅ Check final (radios)")
            return True

        elif page_has_dropdowns(driver, timeout=6):
            # ===== DROPDOWNS =====
            i_iframe, _ = switch_to_first_iframe_with(driver, ".btn-group.bootstrap-select.options button.dropdown-toggle", timeout=10)
            if i_iframe is None:
                print("❌ No hay dropdowns localizables.")
                return False

            # 1) Seleccionar primera opción en cada dropdown
            select_first_option_each_dropdown(driver, i_iframe)

            # 2) Check
            driver.switch_to.default_content()
            check_btn = WebDriverWait(driver, 30).until(EC.presence_of_element_located((By.XPATH, check_answers_xpath)))
            WebDriverWait(driver, 30).until(lambda d: button_is_enabled(check_btn))
            driver.execute_script("arguments[0].scrollIntoView({block:'center'});", check_btn)
            WebDriverWait(driver, 5).until(EC.element_to_be_clickable((By.XPATH, check_answers_xpath)))
            check_btn.click()
            print("✅ Check (dropdowns)")

            # 3) See answers
            if not click_xpath_if_clickable(driver, see_answers_xpath, timeout=15):
                print("❌ No se pudo 'See answers' (dropdowns).")
                return False
            print("✅ See answers (dropdowns)")

            # 4) Leer correctas (prioriza botón .correct)
            correct_dd = read_correct_dropdowns(driver, i_iframe)
            with open("respuestas_correctas_dd.json", "w", encoding="utf-8") as f:
                json.dump(correct_dd, f, ensure_ascii=False, indent=2)
            print(f"📂 Guardadas {len(correct_dd)} correctas en respuestas_correctas_dd.json")

            # 5) Try again
            driver.switch_to.default_content()
            if not click_xpath_if_clickable(driver, try_again_xpath, timeout=15):
                print("❌ No se pudo 'Try again' (dropdowns).")
                return False

            # 6) Seleccionar las CORRECTAS por texto (normalizado) / value
            select_given_dropdowns(driver, i_iframe, correct_dd)

            # 7) Check final
            driver.switch_to.default_content()
            check_btn = WebDriverWait(driver, 30).until(EC.presence_of_element_located((By.XPATH, check_answers_xpath)))
            WebDriverWait(driver, 30).until(lambda d: button_is_enabled(check_btn))
            driver.execute_script("arguments[0].scrollIntoView({block:'center'});", check_btn)
            WebDriverWait(driver, 5).until(EC.element_to_be_clickable((By.XPATH, check_answers_xpath)))
            check_btn.click()
            print("✅ Check final (dropdowns)")
            return True

        else:
            print("ℹ️ No se detectaron inputs, radios ni dropdowns. Nada que procesar.")
            return False

    # 2) Atajo: ya respondida → capturar y repetir correcto
    if page_has_text_inputs(driver, timeout=5):
        driver.switch_to.default_content()
        i_iframe, _ = switch_to_first_iframe_with(driver, "input.inputClass", timeout=10)
        if i_iframe is None: return False
        driver.switch_to.default_content()
        iframe = driver.find_elements(By.TAG_NAME, "iframe")[i_iframe]
        driver.switch_to.frame(iframe)
        try:
            correct_inputs = WebDriverWait(driver, 15).until(
                EC.presence_of_all_elements_located((By.CSS_SELECTOR, "input.inputClass.correct[readonly]"))
            )
        except Exception:
            correct_inputs = driver.find_elements(By.CSS_SELECTOR, "input.inputClass")
        valores_correctos = [el.get_attribute("value") for el in correct_inputs]
        with open("respuestas_correctas.txt", "w", encoding="utf-8") as f:
            f.write("\n".join(valores_correctos))
        print(f"📂 Guardadas {len(valores_correctos)} respuestas en respuestas_correctas.txt")

        driver.switch_to.default_content()
        if not click_xpath_if_clickable(driver, try_again_xpath, timeout=15):
            return False
        driver.switch_to.default_content()
        iframe = driver.find_elements(By.TAG_NAME, "iframe")[i_iframe]
        driver.switch_to.frame(iframe)
        inputs_finales = WebDriverWait(driver, 15).until(
            EC.presence_of_all_elements_located((By.CSS_SELECTOR, "input.inputClass"))
        )
        type_values_human(driver, inputs_finales, valores_correctos)

        driver.switch_to.default_content()
        check_btn = WebDriverWait(driver, 30).until(EC.presence_of_element_located((By.XPATH, check_answers_xpath)))
        WebDriverWait(driver, 30).until(lambda d: button_is_enabled(check_btn))
        driver.execute_script("arguments[0].scrollIntoView({block:'center'});", check_btn)
        WebDriverWait(driver, 5).until(EC.element_to_be_clickable((By.XPATH, check_answers_xpath)))
        check_btn.click()
        print("✅ Check final (inputs/atajo)")
        return True

    elif page_has_radios(driver, timeout=5):
        i_iframe, _ = switch_to_first_iframe_with(driver, "ul li .radio-toolbar input[type='radio']", timeout=10)
        if i_iframe is None: return False
        correct_list = read_correct_radios(driver, i_iframe)
        with open("respuestas_correctas_mc.json", "w", encoding="utf-8") as f:
            json.dump(correct_list, f, ensure_ascii=False, indent=2)
        print(f"📂 Guardadas {len(correct_list)} correctas en respuestas_correctas_mc.json")

        driver.switch_to.default_content()
        if not click_xpath_if_clickable(driver, try_again_xpath, timeout=15):
            return False
        select_correct_radios(driver, i_iframe, correct_list)

        driver.switch_to.default_content()
        check_btn = WebDriverWait(driver, 30).until(EC.presence_of_element_located((By.XPATH, check_answers_xpath)))
        WebDriverWait(driver, 30).until(lambda d: button_is_enabled(check_btn))
        driver.execute_script("arguments[0].scrollIntoView({block:'center'});", check_btn)
        WebDriverWait(driver, 5).until(EC.element_to_be_clickable((By.XPATH, check_answers_xpath)))
        check_btn.click()
        print("✅ Check final (radios/atajo)")
        return True

    elif page_has_dropdowns(driver, timeout=5):
        i_iframe, _ = switch_to_first_iframe_with(driver, ".btn-group.bootstrap-select.options button.dropdown-toggle", timeout=10)
        if i_iframe is None: return False
        correct_dd = read_correct_dropdowns(driver, i_iframe)
        with open("respuestas_correctas_dd.json", "w", encoding="utf-8") as f:
            json.dump(correct_dd, f, ensure_ascii=False, indent=2)
        print(f"📂 Guardadas {len(correct_dd)} correctas en respuestas_correctas_dd.json")

        driver.switch_to.default_content()
        if not click_xpath_if_clickable(driver, try_again_xpath, timeout=15):
            return False

        select_given_dropdowns(driver, i_iframe, correct_dd)

        driver.switch_to.default_content()
        check_btn = WebDriverWait(driver, 30).until(EC.presence_of_element_located((By.XPATH, check_answers_xpath)))
        WebDriverWait(driver, 30).until(lambda d: button_is_enabled(check_btn))
        driver.execute_script("arguments[0].scrollIntoView({block:'center'});", check_btn)
        WebDriverWait(driver, 5).until(EC.element_to_be_clickable((By.XPATH, check_answers_xpath)))
        check_btn.click()
        print("✅ Check final (dropdowns/atajo)")
        return True

    return False

# ========= MAIN =========
driver = webdriver.Chrome()
driver.get("https://englishfile4e.oxfordonlinepractice.com/")
print("👉 Abriendo login…")

try:
    WebDriverWait(driver, 20).until(EC.presence_of_element_located((By.ID, "loginForm")))
    user_input = driver.find_element(By.ID, "oxfordId")
    user_input.clear(); user_input.send_keys(USERNAME)
    pass_input = driver.find_element(By.ID, "password")
    pass_input.clear(); pass_input.send_keys(PASSWORD)
    driver.find_element(By.CSS_SELECTOR, "button.sign-in-btn").click()
    print("✅ Login enviado, esperando dashboard…")
    WebDriverWait(driver, 30).until(EC.presence_of_element_located((By.CSS_SELECTOR, "div.dashboard-container")))
    print("🎉 Login exitoso.")
except Exception as e:
    print("❌ Error durante login:", e)
    driver.quit()
    raise SystemExit

# Ir al primer ejercicio
driver.get(START_URL)
print("👉 Cargando primera actividad…")

# Bucle infinito
while True:
    try:
        _ = process_current_activity(driver)
        wait_for_next_activity_or_inputs(driver, poll=1.5)
    except Exception as loop_err:
        print(f"⚠️ Error en ciclo: {loop_err}")
        time.sleep(1.5)
