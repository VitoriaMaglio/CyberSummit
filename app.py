from flask import Flask, render_template, request
import oracledb
import os

app = Flask(__name__)

def get_connection():
    return oracledb.connect(
        user=os.getenv("DB_USER"),
        password=os.getenv("DB_PASSWORD"),
        dsn=os.getenv("DB_DSN")
    )

@app.route("/", methods=["GET", "POST"])
def index():
    mensagem = None
    tipo = "sucesso"

    if request.method == "POST":
        evento_id = request.form.get("evento_id")

        try:
            conn = get_connection()
            cursor = conn.cursor()

            plsql = """
            DECLARE
                V_EVENTO_ID NUMBER := :evento_id;

                CURSOR C_INSCRICOES IS
                    SELECT I.ID, I.USUARIO_ID, U.EMAIL
                    FROM INSCRICOES I
                    JOIN USUARIOS U ON U.ID = I.USUARIO_ID
                    WHERE I.STATUS = 'PENDING'
                      AND I.EVENTO_ID = V_EVENTO_ID
                    FOR UPDATE;

                V_REG C_INSCRICOES%ROWTYPE;
                V_MOTIVO VARCHAR2(100);

            BEGIN
                OPEN C_INSCRICOES;

                LOOP
                    FETCH C_INSCRICOES INTO V_REG;
                    EXIT WHEN C_INSCRICOES%NOTFOUND;

                    V_MOTIVO := NULL;

                    IF V_REG.EMAIL LIKE '%fake.com' THEN
                        V_MOTIVO := 'Email fake';
                    ELSIF V_REG.EMAIL LIKE '%temp-mail%' THEN
                        V_MOTIVO := 'Email temporario';
                    ELSIF NOT REGEXP_LIKE(V_REG.EMAIL, '.+@.+\\..+') THEN
                        V_MOTIVO := 'Email invalido';
                    END IF;

                    IF V_MOTIVO IS NOT NULL THEN
                        UPDATE INSCRICOES
                        SET STATUS = 'CANCELLED'
                        WHERE CURRENT OF C_INSCRICOES;

                        UPDATE USUARIOS
                        SET TRUST_SCORE = TRUST_SCORE - 15
                        WHERE ID = V_REG.USUARIO_ID;

                        INSERT INTO LOG_AUDITORIA (ID, INSCRICAO_ID, MOTIVO, DATA_LOG)
                        VALUES (SEQ_LOG.NEXTVAL, V_REG.ID, V_MOTIVO, SYSDATE);
                    END IF;

                END LOOP;

                CLOSE C_INSCRICOES;
            END;
            """

            cursor.execute(plsql, evento_id=int(evento_id))
            conn.commit()

            mensagem = f"Varredura do evento {evento_id} executada com sucesso."

        except oracledb.DatabaseError as e:
            error, = e.args
            mensagem = f"Erro Oracle: {error.message}"
            tipo = "erro"
            try:
                conn.rollback()
            except:
                pass

        except Exception as e:
            mensagem = f"Erro: {str(e)}"
            tipo = "erro"
            try:
                conn.rollback()
            except:
                pass

        finally:
            try:
                cursor.close()
            except:
                pass
            try:
                conn.close()
            except:
                pass

    return render_template("index.html", mensagem=mensagem, tipo=tipo)

if __name__ == "__main__":
    app.run(debug=True)